"""Safety validation — rejects unsafe commands before they reach the device."""

from server.models import ActuatorSnapshot, CommandRequest

# Range limits for parameters
PARAM_RANGES = {
    "speed_pct": (0, 100),
    "intensity_pct": (0, 100),
}

# Conflict rules: {target: {state: [(conflicting_target, conflicting_state)]}}
CONFLICT_RULES = {
    "pump_inlet": {
        "on": [("valve_drain", "open")],
    },
}


def validate_command(command: CommandRequest, current_state: ActuatorSnapshot) -> str | None:
    """Return error message if command is unsafe, else None."""

    # Check target exists
    if command.target not in current_state.actuators:
        return f"Unknown actuator: {command.target}"

    # Check parameter ranges
    for param, value in command.params.items():
        if param in PARAM_RANGES:
            lo, hi = PARAM_RANGES[param]
            if not isinstance(value, (int, float)) or not (lo <= value <= hi):
                return f"{param} must be between {lo} and {hi}"

    # Check state validity
    if command.action == "set_state":
        new_state = command.params.get("state")
        allowed = current_state.actuators[command.target].allowed_states
        if new_state not in allowed:
            return f"Invalid state '{new_state}'. Allowed: {allowed}"

    # Check conflict rules
    if command.action == "set_state" and command.target in CONFLICT_RULES:
        new_state = command.params.get("state")
        if new_state in CONFLICT_RULES[command.target]:
            for conflict_target, conflict_state in CONFLICT_RULES[command.target][new_state]:
                if conflict_target in current_state.actuators:
                    if current_state.actuators[conflict_target].state == conflict_state:
                        return (
                            f"Conflict: cannot set {command.target}={new_state} "
                            f"while {conflict_target}={conflict_state}"
                        )

    return None
