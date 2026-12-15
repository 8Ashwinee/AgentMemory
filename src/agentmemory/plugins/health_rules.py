def matches(rule, decision, age):
    field, value = rule["field"], rule["value"]
    if field == "has_evidence":
        return bool(decision["commit"]) == value
    if field == "has_key":
        return bool(decision["key"]) == value
    if field == "age_days":
        return age is not None and age > value
    if field == "body_length":
        return len(decision["body"]) > value
    return value.casefold() in decision[field].casefold()
