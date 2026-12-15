from .hints import explain_error


def _construct_names(loc, spec):
    names = []
    for alt in spec.split("|"):
        translated = loc.t("construct." + alt)
        names.append(alt if translated == "construct." + alt else translated)
    return " / ".join(names)


def render_feedback(loc, result):
    params = dict(result.params)
    if result.key == "feedback.runtime":
        params["explanation"] = loc.t(explain_error(result.stderr))
        params["detail"] = result.stderr.strip()[-600:]
    elif result.key == "feedback.missing":
        params["name"] = _construct_names(loc, params["name"])
    return loc.t(result.key, **params)
