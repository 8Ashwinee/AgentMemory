"""Measure a serialized response, with explicit gold facts and exact citations."""
import json
import math
import statistics


def encoded(value):
    return json.dumps(value, ensure_ascii=False, indent=2)


def measure(text, encoders):
    return {"bytes": len(text.encode()), **{k:len(v.encode_ordinary(text)) for k,v in encoders.items()}}


def timings(values):
    return {"median_ms":round(statistics.median(values),2),
            "p95_ms":round(sorted(values)[math.ceil(.95*len(values))-1],2)}


def score(reference, observed):
    return dict(expected=len(reference), retained=len(reference & observed),
                extra=len(observed-reference), missing=sorted(reference-observed))
