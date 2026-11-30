"""Balance explicit CHON pathway states against CO/H2O/NH3/H2 reservoirs."""
import re

TERM = re.compile(r"([+-]?(?:\d+(?:\.\d*)?|\.\d+))?\s*(\*[A-Za-z][A-Za-z0-9_]*|[A-Za-z][A-Za-z0-9_]*\(g\))")
FORMULA = re.compile(r"([CHON])(\d*)")


def parse_state(label):
    terms = label.split("+")
    if any(not term.strip() for term in terms):
        raise ValueError("Empty component in reaction state")
    state = []
    for term in terms:
        match = TERM.fullmatch(term.strip())
        if not match:
            raise ValueError(f"Invalid component: {term!r}; supply an explicit * or (g) phase")
        coefficient, species = match.groups()
        adsorbed = species.startswith("*")
        state.append({"species": species[1:] if adsorbed else species[:-3],
                      "phase": "ADS" if adsorbed else "GAS",
                      "coefficient": float(coefficient) if coefficient else 1.0})
    return state


def count_elements(state):
    count = dict.fromkeys("CHON", 0.0)
    for term in state:
        formula = term["species"]
        position = 0
        for match in FORMULA.finditer(formula):
            if match.start() != position:
                raise ValueError(f"Invalid CHON formula: {formula!r}")
            element, number = match.groups()
            count[element] += float(number or 1) * term["coefficient"]
            position = match.end()
        if not formula or position != len(formula):
            raise ValueError(f"Invalid CHON formula: {formula!r}")
    return count


def run(reaction_pathway: str, system: str, reference_idx: int = 0) -> dict:
    """Return the existing metadata contract without executing calculations."""
    if system.strip().lower() not in {"electrochem", "electrochemical", "electrochemistry"}:
        raise ValueError(f"Unsupported system: {system!r}; expected ElectroChem")
    labels = [s.strip() for s in reaction_pathway.split(">")]
    if len(labels) < 2 or any(not s for s in labels):
        raise ValueError("A pathway requires at least two nonempty states")
    raw = [parse_state(label) for label in labels]
    reference = count_elements(raw[0 if reference_idx is None else reference_idx])
    states = []
    for label, state in zip(labels, raw):
        count = count_elements(state)
        diff = {element: reference[element] - count[element] for element in reference}
        co, nh3 = diff["C"], diff["N"]
        water = diff["O"] - co
        hydrogen = (diff["H"] - 2 * water - 3 * nh3) / 2
        reservoir = [{"species": species, "phase": "GAS", "coefficient": coefficient}
                     for species, coefficient in (("CO", co), ("H2O", water), ("NH3", nh3), ("H2", hydrogen))
                     if abs(coefficient) > 1e-12]
        states.append({"label": label, "raw_state": state, "balanced_state": state + reservoir})
    ads = [sum(t["coefficient"] for t in s["balanced_state"] if t["phase"] == "ADS") for s in states]
    max_ads = max(ads)
    for state, count in zip(states, ads):
        state["slab_count"] = max_ads - count
    return {"task_type": "balance_string_reaction_pathway", "status": "finished",
            "reaction_pathway": reaction_pathway, "policy": "ElectroChemPolicy", "states": states}
