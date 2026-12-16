import pyomo.environ as pyo
import geometry as geo

from dataclasses import dataclass
from itertools import combinations

@dataclass(frozen=True)
class SolutionData:
    assignments: list
    objective_value: float
    base_objective_value: float
    evaluated_objective_value: float
    distance: float
    radial_squared: float
    crossings: list | None
    iteration: int
    termination: str

@dataclass(frozen=True)
class SolveData:
    best_solution: SolutionData | None
    iterations: int
    termination: str
    stop_reason: str
    constraints_added: int

def create_solver(config):
    solver = pyo.SolverFactory(config.solver["name"])
    if not solver.available(exception_flag=False):
        raise RuntimeError(f"Solver unavailable: {config.solver['name']}")
    solver.options["time_limit"] = (config.solver["time_limit"])
    return solver

def solve_once(solver, model, warm_start=False):
    results = solver.solve(model, tee=True, load_solutions=False, warmstart=warm_start)
    termination = str(results.solver.termination_condition)
    has_solution = len(results.solution) > 0
    if has_solution:
        model.solutions.load_from(results)
    return has_solution, termination

def get_used_physical_links(model):
    return [
        (location1, location2)
        for location1, location2
        in model.PHYSICAL_LINKS
        if pyo.value(model.w[location1, location2]) > 0.5 ]

def get_used_crossings(used_links, location_lookup):
    crossings = []
    for link_a, link_b in combinations(used_links, 2):
        if geo.physical_links_cross(link_a, link_b, location_lookup):
            crossings.append(geo.canonical_crossing(link_a, link_b))
    return crossings

def add_crossing_constraints(model, crossings, added_crossings, initialise_from_incumbent=True):
    new_count = 0
    soft_crossings = hasattr(model, "crossing_indicators")
    for crossing in sorted(crossings):
        if crossing in added_crossings:
            continue
        link_a, link_b = crossing
        if soft_crossings:
            crossing_var = (model.crossing_indicators.add())
            # Initialise for the current incumbent
            if initialise_from_incumbent:
                value_a = pyo.value(model.w[link_a])
                value_b = pyo.value(model.w[link_b])
                crossing_var.set_value(max(0.0, min(1.0, value_a + value_b - 1.0)))
            else:
                crossing_var.set_value(1.0)
            model.crossing_links.add(model.w[link_a] + model.w[link_b] <= 1 + crossing_var )
        else:
            model.crossing_links.add(model.w[link_a] + model.w[link_b] <= 1)
        added_crossings.add(crossing)
        new_count += 1
    # Update the objective to include all known penalties
    if soft_crossings and new_count > 0:
        model.objective.set_value(model.base_objective + model.crossing_penalty * sum(model.crossing_indicators.values()))
    return new_count

def capture_solution(model, prepared_data, crossings, iteration, termination):
    assignments = []
    for station, location in model.STATION_LOCATIONS:
        if pyo.value(model.x[station, location]) > 0.5:
            loc = prepared_data.location_lookup[location]
            assignments.append({
                "Station": station,
                "Location": location,
                "Ring": loc["Ring"],
                "Slot": loc["Slot"],
                "X": loc["X"],
                "Y": loc["Y"]
            })
    base_value = pyo.value(model.base_objective)
    evaluated_value = base_value
    if (crossings is not None and hasattr(model, "crossing_indicators")):
        evaluated_value += (pyo.value(model.crossing_penalty)* len(crossings))
    return SolutionData(
    assignments=assignments,
    objective_value=pyo.value(model.objective),
    base_objective_value=base_value,
    evaluated_objective_value=evaluated_value,
    distance=pyo.value(model.distance),
    radial_squared=pyo.value(model.radial_squared),
    crossings=(None if crossings is None else list(crossings)),
    iteration=iteration,
    termination=termination)

def solution_rank(solution, config):
    crossing_count = (len(solution.crossings) if solution.crossings is not None else 0)
    if config.constraints.get("crossing_mode", "hard" ) == "soft":
        return (solution.evaluated_objective_value, crossing_count)
    return (crossing_count, solution.base_objective_value)

def solve_model(model, prepared_data, config):
    solver = create_solver(config)
    use_crossings = config.constraints["crossing_generation"]
    max_iterations = (config.solver["max_crossing_iterations"] if use_crossings else 1)
    if max_iterations < 1:
        raise ValueError("At least one solver iteration is required")

    best_solution = None
    added_crossings = set()
    crossing_scope = config.constraints.get("crossing_scope", "iterative")
    if crossing_scope not in ("iterative", "exhaustive"):
        raise ValueError(f"Unknown crossing scope: {crossing_scope}")
    if use_crossings and crossing_scope == "exhaustive":
        all_crossings = get_used_crossings(sorted(prepared_data.physical_links), prepared_data.location_lookup)
        new_count = add_crossing_constraints(model, all_crossings, added_crossings, initialise_from_incumbent=False)
        print("Exhaustive crossing constraints:", new_count)
        print("Revised NVARS:", model.nvariables())
        print("Revised NCONSTRAINTS:", model.nconstraints())
        max_iterations = 1
    stop_reason = "iteration_limit"
    for iteration in range(1, max_iterations + 1):
        has_solution, termination = solve_once(solver, model, warm_start=(iteration > 1  and config.solver.get("warm_start", False)))
        if not has_solution:
            stop_reason = "no_incumbent"
            break
        # Evaluate crossings if enabled
        crossings = None
        if use_crossings:
            used_links = get_used_physical_links(model)
            crossings = get_used_crossings(used_links, prepared_data.location_lookup)
        # Capture the current incumbent
        current_solution = capture_solution(
            model,
            prepared_data,
            crossings,
            iteration,
            termination
        )
        # Retain the best incumbent
        if (best_solution is None or solution_rank(current_solution, config) < solution_rank(best_solution, config)):
            best_solution = current_solution
        print(f"Iteration: {iteration}, " f"objective: {current_solution.objective_value:.2f}, " f"termination: {termination}")
        print("Base objective:", current_solution.base_objective_value)
        print("Total track distance:", current_solution.distance)
        print("Squared radial distance:", current_solution.radial_squared)
        print("Evaluated objective:", current_solution.evaluated_objective_value)
        # No crossing generation required
        if not use_crossings:
            stop_reason = "single_solve"
            break
        print(f"Detected crossings: {len(crossings)}")
        # Crossing-free under current geometry tests
        if not crossings:
            stop_reason = "no_crossings"
            break
        # Do not add constraints after the final solve
        if crossing_scope == "exhaustive":
            stop_reason = "exhaustive_solve"
            break
        if iteration == max_iterations:
            break
        new_count = add_crossing_constraints(model, crossings, added_crossings)
        print(f"New crossing constraints: {new_count}")
        if new_count == 0:
            if config.constraints.get("crossing_mode", "hard") == "soft":
                stop_reason = "no_new_crossings_to_price"
            else:
                stop_reason = "no_new_constraints"
            break
    return SolveData(
        best_solution=best_solution,
        iterations=iteration,
        termination=termination,
        stop_reason=stop_reason,
        constraints_added=len(added_crossings)
    )


