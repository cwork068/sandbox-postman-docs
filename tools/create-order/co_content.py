"""Shared content for the Create Order module: request bodies, validation cases, error examples,
and the Markdown documentation text used by both the Postman collections and the OpenAPI file."""
import copy
import json

REQ_ID = "6f1c2a8e-4b1d-4f7a-9a51-1c2b3d4e5f60"
REF = "HB2-ORD-100045"
TRACK = "HB2T000100045"
BOOKING = "PG000104512"
TS = "2026-12-09T10:15:30"
TS_PICKUP = "2026-12-09T10:20:05"

STATES = "NSW, VIC, QLD, WA, SA, TAS, NT, ACT"
CONTENT_TYPES = [
    ("DOCUMENTS", "Documents"), ("CLOTHING_APPAREL", "Clothing and apparel"),
    ("BOOKS_STATIONERY", "Books and stationery"), ("HEALTH_BEAUTY", "Health and beauty products"),
    ("TOYS_GAMES", "Toys and games"), ("FOOD_PERISHABLES", "Food and perishable items"),
    ("HOMEWARES", "Homewares"), ("JEWELLERY_ACCESSORIES", "Jewellery and accessories"),
    ("AUTOMOTIVE_PARTS", "Automotive parts"), ("ELECTRONICS", "Electronics"), ("OTHER", "Other contents"),
]


# ------------------------------------------------------------------ request bodies
def base_order():
    return {
        "carrier_code": "YTO",
        "reference": REF,
        "tracking_number": TRACK,
        "origin": {
            "business_name": "Acme Pty Ltd", "first_name": "Jane", "last_name": "Doe",
            "email": "jane@acme.com.au", "phone": "0412345678",
            "address": {"line1": "1 George St", "line2": "Level 2", "suburb": "SYDNEY",
                        "state": "NSW", "postcode": "2000", "country": "AU"},
        },
        "destination": {
            "business_name": None, "first_name": "Tom", "last_name": "Lee",
            "email": "tom@example.com", "phone": "0498765432",
            "address": {"line1": "5 Queen St", "line2": None, "suburb": "MELBOURNE",
                        "state": "VIC", "postcode": "3000", "country": "AU"},
        },
        "parcel": {"weight_kg": 1.5, "length_cm": 20, "width_cm": 15, "height_cm": 10,
                   "value_aud": 50.00, "content_type": "CLOTHING_APPAREL"},
        "additional": {"signature_on_delivery": False, "parcel_protection": False},
    }


def base_pickup():
    return {"booking_id": BOOKING, "tracking_number": TRACK, "pickup_date": "2026-12-15T00:00:00+11:00"}


def pickup_loc():
    """A full pickup_location (a warehouse in the same state as the order origin)."""
    return {
        "business_name": "Acme Warehouse", "first_name": "Sam", "last_name": "Perera",
        "email": "warehouse@acme.com.au", "phone": "0412000111",
        "address": {"line1": "20 Industrial Rd", "line2": None, "suburb": "ALEXANDRIA",
                    "state": "NSW", "postcode": "2015", "country": "AU"},
    }


def origin_contact():
    """The order origin, used as the default pickup location."""
    return base_order()["origin"]


def setp(obj, path, value):
    o = obj
    parts = path.split(".")
    for p in parts[:-1]:
        o = o[p]
    o[parts[-1]] = value
    return obj


def dropp(obj, path):
    o = obj
    parts = path.split(".")
    for p in parts[:-1]:
        o = o[p]
    o.pop(parts[-1], None)
    return obj


def body_json(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False)


# ------------------------------------------------------------------ response envelopes
def envelope(status, message, data=None, ts=TS, rid=REQ_ID):
    return {"timestamp": ts, "request_id": rid, "status_code": status, "message": message, "data": data}


def fcode(path):
    return path.replace(".address.", ".").replace(".", "_").upper()


def verr(path, reason_code, text, message=None):
    """One validation error object. reason_code is the full code."""
    return {"field": path, "code": reason_code, "message": message or f"{path}: {text}"}


def order_failure(errors, message="Order validation failed", ref=REF, status=400, ts=TS, rid=REQ_ID):
    return envelope(status, message, {"reference": ref, "errors": errors}, ts, rid)


def simple_error(status, message, code, field="", ts=TS, rid=REQ_ID, ref=None, extra=None):
    data = {"errors": [{"field": field, "code": code, "message": message}]}
    if ref:
        data = {"reference": ref, **data}
    if extra:
        data.update(extra)
    return envelope(status, message, data, ts, rid)


# ------------------------------------------------------------------ order validation cases
# Each case: dict(name, http, mutate(body)->body, response(body)->dict, group)
def order_cases():
    cases = []

    def add(group, name, mutate, errors, http=400, message="Order validation failed", code_status=None):
        cases.append({"group": group, "name": name, "mutate": mutate, "http": http,
                      "response": order_failure(errors, message, status=code_status or http)})

    # --- top-level fields
    add("Order", "carrier_code unknown", lambda b: setp(b, "carrier_code", "XXX"),
        [verr("carrier_code", "INVALID_CARRIER_CODE", "Invalid value. Please provide a supported carrier code.")])
    add("Order", "tracking_number invalid characters", lambda b: setp(b, "tracking_number", "HB2-T0001"),
        [verr("tracking_number", "INVALID_TRACKING_NUMBER_FORMAT", "Only letters and digits are allowed.")])
    long_ref = "HB2-ORD-" + "0" * 93  # 101 characters
    cases.append({"group": "Order", "name": "reference too long", "http": 400,
                  "mutate": lambda b: setp(b, "reference", long_ref),
                  "response": order_failure([verr("reference", "REFERENCE_TOO_LONG", "Maximum length is 100 characters.")],
                                            ref=long_ref[:100])})
    add("Order", "origin missing", lambda b: dropp(b, "origin"),
        [verr("origin", "ORIGIN_REQUIRED", "", "Origin details is required")])
    add("Order", "destination missing", lambda b: dropp(b, "destination"),
        [verr("destination", "DESTINATION_REQUIRED", "", "Destination details is required")])

    for p, who in (("origin", "origin"), ("destination", "destination")):
        def P(s, p=p):
            return f"{p}.{s}"

        add(p.title(), f"{p} address missing", lambda b, p=p: dropp(b, f"{p}.address"),
            [verr(P("address"), f"{fcode(P('address'))}_REQUIRED", "This field is required.")])
        # names
        for fld in ("first_name", "last_name"):
            path = P(fld)
            c = fcode(path)
            add(p.title(), f"{path} missing", lambda b, path=path: dropp(b, path),
                [verr(path, f"{c}_REQUIRED", "This field is required.")])
            add(p.title(), f"{path} too short", lambda b, path=path: setp(b, path, "A"),
                [verr(path, f"{c}_TOO_SHORT", "Must be at least 2 characters.")])
            add(p.title(), f"{path} too long", lambda b, path=path: setp(b, path, "A" * 101),
                [verr(path, f"{c}_TOO_LONG", "Only 100 characters allowed.")])
            add(p.title(), f"{path} invalid characters", lambda b, path=path: setp(b, path, "Alex123"),
                [verr(path, f"INVALID_{c}_FORMAT", "Only letters, spaces, and ( - ' ) are allowed")])
        path = P("business_name")
        c = fcode(path)
        add(p.title(), f"{path} whitespace only", lambda b, path=path: setp(b, path, "   "),
            [verr(path, f"{c}_BLANK", "This field is required.")])
        add(p.title(), f"{path} too long", lambda b, path=path: setp(b, path, "A" * 101),
            [verr(path, f"{c}_TOO_LONG", "Only 100 characters allowed.")])
        add(p.title(), f"{path} invalid characters", lambda b, path=path: setp(b, path, "Acme & Sons"),
            [verr(path, f"INVALID_{c}_FORMAT", "Only letters, spaces, and ( . , - ' ) are allowed")])
        # email
        path = P("email")
        c = fcode(path)
        if p == "destination":
            add(p.title(), f"{path} missing", lambda b, path=path: dropp(b, path),
                [verr(path, f"{c}_REQUIRED", "This field is required.")])
        add(p.title(), f"{path} invalid format", lambda b, path=path: setp(b, path, "not-an-email"),
            [verr(path, f"INVALID_{c}_FORMAT", "This field format is incorrect.")])
        add(p.title(), f"{path} too long", lambda b, path=path: setp(b, path, "a" * 95 + "@x.com"),
            [verr(path, f"{c}_TOO_LONG", "Maximum length is 100 characters.")])
        # phone
        path = P("phone")
        c = fcode(path)
        if p == "destination":
            add(p.title(), f"{path} missing", lambda b, path=path: dropp(b, path),
                [verr(path, f"{c}_REQUIRED", "This field is required.")])
        add(p.title(), f"{path} invalid format", lambda b, path=path: setp(b, path, "abc123"),
            [verr(path, f"INVALID_{c}_FORMAT", "This field format is incorrect.")])
        add(p.title(), f"{path} too long", lambda b, path=path: setp(b, path, "0" * 21),
            [verr(path, f"{c}_TOO_LONG", "Maximum length is 20 characters.")])
        # address
        for fld, label in (("line1", "line1"), ("suburb", "suburb"), ("state", "state")):
            path = P(f"address.{fld}")
            c = fcode(path)
            add(p.title(), f"{path} missing", lambda b, path=path: dropp(b, path),
                [verr(path, f"{c}_REQUIRED", "This field is required.")])
        path = P("address.state")
        add(p.title(), f"{path} unknown", lambda b, path=path: setp(b, path, "XX"),
            [verr(path, f"INVALID_{fcode(path)}", f"Invalid value. Accepted values are {STATES}.")])
        path = P("address.postcode")
        c = fcode(path)
        add(p.title(), f"{path} missing", lambda b, path=path: dropp(b, path),
            [verr(path, f"{c}_REQUIRED", "This field is required.")])
        add(p.title(), f"{path} invalid", lambda b, path=path: setp(b, path, "20A0"),
            [verr(path, f"INVALID_{c}_FORMAT", "Invalid postcode.")])
        path = P("address.country")
        c = fcode(path)
        add(p.title(), f"{path} missing", lambda b, path=path: dropp(b, path),
            [verr(path, f"{c}_REQUIRED", "This field is required.")])
        add(p.title(), f"{path} lowercase", lambda b, path=path: setp(b, path, "au"),
            [verr(path, f"INVALID_{c}_FORMAT", "Invalid country format."),
             verr(path, f"INVALID_{c}", "Invalid country. Expected value: 'AU'.")])
        add(p.title(), f"{path} not AU", lambda b, path=path: setp(b, path, "NZ"),
            [verr(path, f"INVALID_{c}", "Invalid country. Expected value: 'AU'.")])

    # --- parcel
    add("Parcel", "parcel missing", lambda b: dropp(b, "parcel"),
        [verr("parcel", "PARCEL_REQUIRED", "", "Parcel info details are missing")])
    for fld in ("weight_kg", "length_cm", "width_cm", "height_cm"):
        path = f"parcel.{fld}"
        c = fcode(path)
        add("Parcel", f"{path} missing", lambda b, path=path: dropp(b, path),
            [verr(path, f"{c}_REQUIRED", "This field is required.")])
        add("Parcel", f"{path} zero", lambda b, path=path: setp(b, path, 0),
            [verr(path, f"{c}_MUST_BE_GREATER_THAN_ZERO", "This field must be greater than 0.")])
        add("Parcel", f"{path} negative", lambda b, path=path: setp(b, path, -1),
            [verr(path, f"{c}_MUST_BE_GREATER_THAN_ZERO", "This field must be greater than 0.")])
        add("Parcel", f"{path} numeric string", lambda b, path=path: setp(b, path, "10"),
            [verr(path, f"{c}_MUST_BE_NUMERIC", "This field must be a numeric value.")])
    add("Parcel", "parcel.content_type missing", lambda b: dropp(b, "parcel.content_type"),
        [verr("parcel.content_type", "PARCEL_CONTENT_TYPE_REQUIRED", "This field is required.")])
    add("Parcel", "parcel.content_type unknown", lambda b: setp(b, "parcel.content_type", "TOYS"),
        [verr("parcel.content_type", "INVALID_PARCEL_CONTENT_TYPE",
              "Invalid value. Please provide a valid content type.")])

    def protect(b):
        b["additional"]["parcel_protection"] = True
        return b
    add("Parcel", "parcel.value_aud missing with parcel protection",
        lambda b: dropp(protect(b), "parcel.value_aud"),
        [verr("parcel.value_aud", "PARCEL_VALUE_AUD_REQUIRED", "This field is required when Parcel protection is true.")])
    add("Parcel", "parcel.value_aud zero with parcel protection",
        lambda b: setp(protect(b), "parcel.value_aud", 0),
        [verr("parcel.value_aud", "PARCEL_VALUE_AUD_MUST_BE_GREATER_THAN_ZERO", "This field must be greater than 0.")])
    add("Parcel", "parcel.value_aud negative with parcel protection",
        lambda b: setp(protect(b), "parcel.value_aud", -5),
        [verr("parcel.value_aud", "PARCEL_VALUE_AUD_MUST_BE_GREATER_THAN_ZERO", "This field must be greater than 0.")])
    add("Parcel", "parcel.value_aud numeric string",
        lambda b: setp(b, "parcel.value_aud", "50"),
        [verr("parcel.value_aud", "PARCEL_VALUE_AUD_MUST_BE_NUMERIC", "This field must be a numeric value.")])

    def heavy(b):
        return setp(b, "parcel.weight_kg", 30)
    add("Parcel", "Applicable weight above 22 kg (actual weight)", heavy,
        [verr("parcel.weight_kg", "PARCEL_WEIGHT_LIMIT_EXCEEDED",
              "", "The parcel weight or dimensions exceed the maximum size supported by the available carriers.")])

    def cubic(b):
        b["parcel"].update({"weight_kg": 5, "length_cm": 60, "width_cm": 50, "height_cm": 40})
        return b
    add("Parcel", "Applicable weight above 22 kg (cubic weight)", cubic,
        [verr("parcel.weight_kg", "PARCEL_WEIGHT_LIMIT_EXCEEDED",
              "", "The parcel weight or dimensions exceed the maximum size supported by the available carriers.")])

    # --- multiple errors in one response
    def many(b):
        dropp(b, "origin.first_name")
        setp(b, "destination.address.postcode", "20A0")
        setp(b, "parcel.weight_kg", 0)
        return b
    add("Order", "multiple validation errors", many,
        [verr("origin.first_name", "ORIGIN_FIRST_NAME_REQUIRED", "This field is required."),
         verr("destination.address.postcode", "INVALID_DESTINATION_POSTCODE_FORMAT", "Invalid postcode."),
         verr("parcel.weight_kg", "PARCEL_WEIGHT_KG_MUST_BE_GREATER_THAN_ZERO", "This field must be greater than 0.")])
    return cases


# ------------------------------------------------------------------ order non-validation examples
def order_other_errors():
    """(http, name, note, mutate, headers_override, query_override, response)"""
    out = []

    def add(http, name, response, mutate=None, drop_header=None, query=None, note="", set_header=None):
        out.append(dict(http=http, name=name, response=response, mutate=mutate, drop_header=drop_header,
                        query=query, note=note, set_header=set_header))

    add(400, "format not supported", simple_error(400, "format: Invalid value. Accepted value is BASE64.", "INVALID_FORMAT", "format"),
        query={"format": "PNG"})
    add(400, "Customer-Client-Id header missing",
        simple_error(400, "Customer-Client-Id header is required.", "CUSTOMER_CLIENT_ID_REQUIRED", "Customer-Client-Id"),
        drop_header="Customer-Client-Id")
    add(400, "Idempotency-Key too long",
        simple_error(400, "Idempotency-Key must be at most 128 characters.", "INVALID_IDEMPOTENCY_KEY", "Idempotency-Key"),
        set_header={"Idempotency-Key": "k" * 129}, note="The Idempotency-Key is longer than 128 characters.")
    add(400, "Malformed JSON",
        envelope(400, "Invalid JSON format. Please check your request body and try again.", None),
        note="The request body is not valid JSON.")
    add(400, "Array instead of order object",
        envelope(400, "Invalid JSON format. Please check your request body and try again.", None),
        mutate=lambda b: [b], note="The body must be one JSON object, not an array.")
    add(401, "Missing or unreadable Bearer token",
        envelope(401, "Invalid Bearer token: could not extract username", None))
    add(403, "Customer client not permitted",
        simple_error(403, "Access denied for the supplied customer client ID.", "CUSTOMER_CLIENT_NOT_PERMITTED", "Customer-Client-Id"))
    add(409, "Idempotency-Key reused with a different request",
        simple_error(409, "This Idempotency-Key was already used with a different request body.", "IDEMPOTENCY_KEY_REUSED",
                     "Idempotency-Key", ref=REF),
        note="Send the same Idempotency-Key only when you retry the identical request.")
    add(409, "Duplicate tracking number",
        simple_error(409, "An order with this tracking number already exists.", "DUPLICATE_TRACKING_NUMBER",
                     "tracking_number", ref=REF))
    add(422, "Signature on delivery not available",
        simple_error(422, "Signature on delivery is not available for this carrier, lane or value.",
                     "SIGNATURE_ON_DELIVERY_NOT_AVAILABLE", "additional.signature_on_delivery", ref=REF),
        mutate=lambda b: setp(b, "additional.signature_on_delivery", True))
    add(422, "Parcel protection not available",
        simple_error(422, "Parcel protection is not available for this carrier, lane or value.",
                     "PARCEL_PROTECTION_NOT_AVAILABLE", "additional.parcel_protection", ref=REF),
        mutate=lambda b: setp(b, "additional.parcel_protection", True))
    add(422, "Carrier not available for this lane",
        simple_error(422, "No service is available for this order on the selected route. Check the origin and destination, or choose a different carrier.",
                     "CARRIER_NOT_AVAILABLE", ref=REF))
    add(500, "Internal server error",
        simple_error(500, "An unexpected error occurred. Quote the request_id when you contact support.", "INTERNAL_ERROR"))
    add(503, "Service unavailable",
        simple_error(503, "The service is temporarily unavailable. Retry with an increasing delay.", "SERVICE_UNAVAILABLE"))
    return out


# ------------------------------------------------------------------ success responses
def price_basic():
    return {"currency": "AUD", "base_rate": "9.52", "addons": [],
            "surcharges": [{"code": "FUEL", "name": "Fuel Surcharge", "amount": "4.76"},
                           {"code": "GST", "name": "GST", "amount": "1.43"}], "total": "15.71"}


def price_addons():
    return {"currency": "AUD", "base_rate": "9.52",
            "addons": [{"code": "PARCEL_PROTECTION", "name": "Parcel Protection", "amount": "18.16"},
                       {"code": "SIGNATURE_ON_DELIVERY", "name": "Signature on Delivery", "amount": "2.00"}],
            "surcharges": [{"code": "FUEL", "name": "Fuel Surcharge", "amount": "4.76"},
                           {"code": "GST", "name": "GST", "amount": "3.44"}], "total": "37.88"}


def order_ok(price, base64=None):
    return envelope(201, "Order created", {
        "booking_id": BOOKING, "reference": REF, "tracking_number": TRACK, "carrier": "YTO",
        "parcel": {"applicable_weight_kg": 1.5}, "price": price,
        "label": {"format": "PDF", "size": "4x6",
                  "url": "https://<label-cdn>/labels/HB2T000100045/2f9c0d1e.pdf", "base64": base64}})


def pickup_ok(location=None):
    return envelope(201, "Pickup requested", {
        "pickup_id": "PU000000871", "booking_id": BOOKING, "tracking_number": TRACK,
        "pickup_date": "2026-12-15T00:00:00+11:00", "estimated_delivery_days": 4,
        "pickup_location": location if location is not None else origin_contact()},
        ts=TS_PICKUP, rid="9d2e4f10-7c3b-4a8e-b1d2-3e4f5a6b7c80")


def pickup_success_cases():
    """(name, mutate, response). The first one is the plain request with no pickup_location."""
    def with_loc(b):
        b["pickup_location"] = pickup_loc()
        return b

    def with_addr_only(b):
        b["pickup_location"] = {"address": pickup_loc()["address"]}
        return b

    addr_loc = origin_contact()
    addr_loc["address"] = pickup_loc()["address"]
    return [
        ("Pickup requested", None, pickup_ok()),
        ("Pickup requested with pickup_location", with_loc, pickup_ok(pickup_loc())),
        ("Pickup requested with pickup_location address only", with_addr_only, pickup_ok(addr_loc)),
    ]


# ------------------------------------------------------------------ pickup cases
def pickup_cases():
    """Each case: dict(http, name, mutate, response, note, drop_header, oa). oa=False keeps the case
    in Postman only (the OpenAPI file shows a short list)."""
    cases = []

    def add(http, name, mutate, response, note="", drop_header=None, oa=True):
        cases.append(dict(http=http, name=name, mutate=mutate, response=response, note=note,
                          drop_header=drop_header, oa=oa))

    def pf(path, code, text, message=None):
        return envelope(400, "Pickup validation failed",
                        {"booking_id": BOOKING, "errors": [verr(path, code, text, message)]},
                        ts=TS_PICKUP, rid="9d2e4f10-7c3b-4a8e-b1d2-3e4f5a6b7c80")

    add(400, "booking_id missing", lambda b: dropp(b, "booking_id"),
        envelope(400, "Pickup validation failed", {"errors": [verr("booking_id", "BOOKING_ID_REQUIRED", "This field is required.")]},
                 ts=TS_PICKUP, rid="9d2e4f10-7c3b-4a8e-b1d2-3e4f5a6b7c80"))
    add(400, "tracking_number missing", lambda b: dropp(b, "tracking_number"),
        pf("tracking_number", "TRACKING_NUMBER_REQUIRED", "This field is required."))
    add(400, "tracking_number invalid characters", lambda b: setp(b, "tracking_number", "HB2-T0001"),
        pf("tracking_number", "INVALID_TRACKING_NUMBER_FORMAT", "Only letters and digits are allowed."))
    add(400, "tracking_number does not belong to the booking", lambda b: setp(b, "tracking_number", "HB2T999999999"),
        pf("tracking_number", "TRACKING_NUMBER_MISMATCH", "This tracking number does not belong to the booking."))
    add(400, "pickup_date missing", lambda b: dropp(b, "pickup_date"),
        pf("pickup_date", "PICKUP_DATE_REQUIRED", "This field is required."))
    add(400, "pickup_date invalid format", lambda b: setp(b, "pickup_date", "15/12/2026"),
        pf("pickup_date", "INVALID_PICKUP_DATE_FORMAT",
           "Invalid date format. Expected format is YYYY-MM-DDThh:mm:ss+hh:mm."))
    add(400, "pickup_date impossible date", lambda b: setp(b, "pickup_date", "2026-02-30T00:00:00+11:00"),
        pf("pickup_date", "INVALID_PICKUP_DATE_FORMAT",
           "Invalid date format. Expected format is YYYY-MM-DDThh:mm:ss+hh:mm."))
    add(400, "pickup_date in the past", lambda b: setp(b, "pickup_date", "2026-12-01T00:00:00+11:00"),
        pf("pickup_date", "PICKUP_DATE_IN_PAST",
           "Your preferred pickup date is in the past. Use a future date to move forward."))
    add(400, "pickup_date on a weekend", lambda b: setp(b, "pickup_date", "2026-12-19T00:00:00+11:00"),
        pf("pickup_date", "PICKUP_DATE_WEEKEND", "Pickup date cannot be a weekend."))
    add(400, "pickup_date on a holiday", lambda b: setp(b, "pickup_date", "2026-12-25T00:00:00+11:00"),
        pf("pickup_date", "PICKUP_DATE_HOLIDAY", "Pickup date cannot be a holiday."))
    add(400, "Malformed JSON", None,
        envelope(400, "Invalid JSON format. Please check your request body and try again.", None,
                 ts=TS_PICKUP, rid="9d2e4f10-7c3b-4a8e-b1d2-3e4f5a6b7c80"),
        note="The request body is not valid JSON.")

    # --- pickup_location
    def withloc(fn):
        def m(b):
            loc = pickup_loc()
            fn(loc)
            b["pickup_location"] = loc
            return b
        return m

    def ploc(name, fn, path, code, text, message=None, oa=False):
        add(400, f"pickup_location.{name}" if not name.startswith("pickup_location") else name,
            withloc(fn), pf(path, code, text, message), oa=oa)

    ploc("address missing", lambda l: dropp(l, "address"), "pickup_location.address",
         "PICKUP_LOCATION_ADDRESS_REQUIRED", "This field is required.", oa=True)
    ploc("first_name missing when last_name is sent", lambda l: dropp(l, "first_name"),
         "pickup_location.first_name", "PICKUP_LOCATION_FIRST_NAME_REQUIRED",
         "This field is required when pickup_location.last_name is sent.")
    ploc("last_name missing when first_name is sent", lambda l: dropp(l, "last_name"),
         "pickup_location.last_name", "PICKUP_LOCATION_LAST_NAME_REQUIRED",
         "This field is required when pickup_location.first_name is sent.")
    for fld, short, bad in (("first_name", "S", "Sam2"), ("last_name", "P", "Perera#")):
        path, c = f"pickup_location.{fld}", f"PICKUP_LOCATION_{fld.upper()}"
        ploc(f"{fld} too short", lambda l, fld=fld, v=short: setp(l, fld, v), path, f"{c}_TOO_SHORT",
             "Must be at least 2 characters.")
        ploc(f"{fld} too long", lambda l, fld=fld: setp(l, fld, "A" * 101), path, f"{c}_TOO_LONG",
             "Only 100 characters allowed.")
        ploc(f"{fld} invalid characters", lambda l, fld=fld, v=bad: setp(l, fld, v), path,
             f"INVALID_{c}_FORMAT", "Only letters, spaces, and ( - ' ) are allowed")
    path = "pickup_location.business_name"
    ploc("business_name whitespace only", lambda l: setp(l, "business_name", "   "), path,
         "PICKUP_LOCATION_BUSINESS_NAME_BLANK", "This field is required.")
    ploc("business_name too long", lambda l: setp(l, "business_name", "A" * 101), path,
         "PICKUP_LOCATION_BUSINESS_NAME_TOO_LONG", "Only 100 characters allowed.")
    ploc("business_name invalid characters", lambda l: setp(l, "business_name", "Acme @ Warehouse"), path,
         "INVALID_PICKUP_LOCATION_BUSINESS_NAME_FORMAT", "Only letters, spaces, and ( . , - ' ) are allowed")
    ploc("email invalid format", lambda l: setp(l, "email", "warehouse.acme.com.au"), "pickup_location.email",
         "INVALID_PICKUP_LOCATION_EMAIL_FORMAT", "This field format is incorrect.")
    ploc("email too long", lambda l: setp(l, "email", "a" * 89 + "@acme.com.au"), "pickup_location.email",
         "PICKUP_LOCATION_EMAIL_TOO_LONG", "Maximum length is 100 characters.")
    ploc("phone invalid format", lambda l: setp(l, "phone", "04-12ABC"), "pickup_location.phone",
         "INVALID_PICKUP_LOCATION_PHONE_FORMAT", "This field format is incorrect.")
    ploc("phone too long", lambda l: setp(l, "phone", "+61 412 000 111 222 333"), "pickup_location.phone",
         "PICKUP_LOCATION_PHONE_TOO_LONG", "Maximum length is 20 characters.")
    for fld in ("line1", "suburb", "state"):
        ploc(f"address.{fld} missing", lambda l, fld=fld: dropp(l, f"address.{fld}"),
             f"pickup_location.address.{fld}", f"PICKUP_LOCATION_{fld.upper()}_REQUIRED",
             "This field is required.")
    ploc("address.state unknown", lambda l: setp(l, "address.state", "NEW SOUTH WALES"),
         "pickup_location.address.state", "INVALID_PICKUP_LOCATION_STATE",
         f"Invalid value. Accepted values are {STATES}.")
    ploc("address.postcode missing", lambda l: dropp(l, "address.postcode"),
         "pickup_location.address.postcode", "PICKUP_LOCATION_POSTCODE_REQUIRED", "This field is required.")
    ploc("address.postcode invalid", lambda l: setp(l, "address.postcode", "20A5"),
         "pickup_location.address.postcode", "INVALID_PICKUP_LOCATION_POSTCODE_FORMAT", "Invalid postcode.")
    ploc("address.country missing", lambda l: dropp(l, "address.country"),
         "pickup_location.address.country", "PICKUP_LOCATION_COUNTRY_REQUIRED", "This field is required.")
    cpath = "pickup_location.address.country"
    add(400, "pickup_location.address.country lowercase",
        withloc(lambda l: setp(l, "address.country", "au")),
        envelope(400, "Pickup validation failed", {"booking_id": BOOKING, "errors": [
            verr(cpath, "INVALID_PICKUP_LOCATION_COUNTRY_FORMAT", "Invalid country format."),
            verr(cpath, "INVALID_PICKUP_LOCATION_COUNTRY", "Invalid country. Expected value: 'AU'.")]},
            ts=TS_PICKUP, rid="9d2e4f10-7c3b-4a8e-b1d2-3e4f5a6b7c80"), oa=False)
    ploc("address.country not AU", lambda l: setp(l, "address.country", "NZ"), cpath,
         "INVALID_PICKUP_LOCATION_COUNTRY", "Invalid country. Expected value: 'AU'.")

    def many_loc(b):
        setp(b, "pickup_date", "2026-12-15")
        loc = pickup_loc()
        loc["first_name"] = "S"
        dropp(loc, "address.postcode")
        b["pickup_location"] = loc
        return b
    add(400, "multiple validation errors with pickup_location", many_loc,
        envelope(400, "Pickup validation failed", {"booking_id": BOOKING, "errors": [
            verr("pickup_date", "INVALID_PICKUP_DATE_FORMAT",
                 "Invalid date format. Expected format is YYYY-MM-DDThh:mm:ss+hh:mm."),
            verr("pickup_location.first_name", "PICKUP_LOCATION_FIRST_NAME_TOO_SHORT",
                 "Must be at least 2 characters."),
            verr("pickup_location.address.postcode", "PICKUP_LOCATION_POSTCODE_REQUIRED",
                 "This field is required.")]},
            ts=TS_PICKUP, rid="9d2e4f10-7c3b-4a8e-b1d2-3e4f5a6b7c80"))

    def other_state(b):
        loc = pickup_loc()
        loc["address"] = {"line1": "5 Queen St", "line2": None, "suburb": "MELBOURNE",
                          "state": "VIC", "postcode": "3000", "country": "AU"}
        b["pickup_location"] = loc
        return b
    add(400, "pickup_location in a different state from the order origin", other_state,
        pf("pickup_location.address.state", "PICKUP_LOCATION_STATE_MISMATCH",
           "The pickup location must be in the same state as the order origin."))
    add(400, "Customer-Client-Id header missing", None,
        simple_error(400, "Customer-Client-Id header is required.", "CUSTOMER_CLIENT_ID_REQUIRED",
                     "Customer-Client-Id", ts=TS_PICKUP, rid="9d2e4f10-7c3b-4a8e-b1d2-3e4f5a6b7c80"),
        drop_header="Customer-Client-Id")
    t = dict(ts=TS_PICKUP, rid="9d2e4f10-7c3b-4a8e-b1d2-3e4f5a6b7c80")
    add(401, "Missing or unreadable Bearer token", None,
        envelope(401, "Invalid Bearer token: could not extract username", None, **t))
    add(403, "Customer client not permitted", None,
        simple_error(403, "Access denied for the supplied customer client ID.", "CUSTOMER_CLIENT_NOT_PERMITTED", "Customer-Client-Id", **t))
    add(404, "Booking not found", lambda b: setp(b, "booking_id", "PG000000000"),
        simple_error(404, "No order was found for this booking ID.", "BOOKING_NOT_FOUND", "booking_id", **t))
    add(409, "Pickup already requested", None,
        simple_error(409, "A pickup was already requested for this booking.", "PICKUP_ALREADY_REQUESTED", "booking_id", **t))
    add(409, "Idempotency-Key reused with a different request", None,
        simple_error(409, "This Idempotency-Key was already used with a different request body.", "IDEMPOTENCY_KEY_REUSED",
                     "Idempotency-Key", **t))
    unserv = "No service is available to collect from this pickup location for the order's carrier and destination. Check the pickup address, or leave pickup_location out to collect from the order origin."

    def far_loc(b):
        loc = pickup_loc()
        loc["address"] = {"line1": "1 Station St", "line2": None, "suburb": "BOURKE",
                          "state": "NSW", "postcode": "2840", "country": "AU"}
        b["pickup_location"] = loc
        return b
    add(422, "pickup_location not serviceable", far_loc,
        envelope(422, unserv, {"booking_id": BOOKING, "errors": [
            {"field": "pickup_location.address", "code": "PICKUP_LOCATION_NOT_SERVICEABLE", "message": unserv}]}, **t))
    add(500, "Internal server error", None,
        simple_error(500, "An unexpected error occurred. Quote the request_id when you contact support.", "INTERNAL_ERROR", **t))
    add(503, "Service unavailable", None,
        simple_error(503, "The service is temporarily unavailable. Retry with an increasing delay.", "SERVICE_UNAVAILABLE", **t))
    return cases


# ------------------------------------------------------------------ documentation text
def content_type_table():
    return "\n".join(f"| `{v}` | {d} |" for v, d in CONTENT_TYPES)


ORDER_DESC = f"""Create one order for a carrier and get its shipping label in the same response. The order is created for the customer named in the `Customer-Client-Id` header.

## Request

`POST /v1/labels[?format=BASE64]`

### Headers

| Header | Required | Value | Description |
| --- | --- | --- | --- |
| `Authorization` | Yes | `Bearer {{access_token}}` | Access token from **Authentication > Generate Token**. |
| `Customer-Client-Id` | Yes | Customer client ID | The customer client the order is created for. |
| `Idempotency-Key` | No | UUID | Makes the call safe to retry. Send the same key only when you repeat the identical request. Up to 128 characters. |
| `Content-Type` | Yes | `application/json` | The body is JSON. |

### Query parameters

| Parameter | Required | Description |
| --- | --- | --- |
| `format` | No | Send `BASE64` to also receive the label as a Base64 string in `data.label.base64`. Without it, `base64` is `null` and you download the PDF from `data.label.url`. |

## Request body

Send **one JSON object**. An array is rejected.

| Field | Type | Required | Rules |
| --- | --- | --- | --- |
| `carrier_code` | string | No | The carrier that delivers the order, for example `YTO`. Send it to choose a specific carrier. |
| `reference` | string | Recommended | Your own reference, up to 100 characters. It is returned in the response and in every error. |
| `tracking_number` | string | No | Letters and digits only. It must be unique. The tracking number is returned in `data.tracking_number`. Use it to request a pickup. |
| `origin` | object | Yes | Sender contact and address. |
| `destination` | object | Yes | Recipient contact and address. |
| `parcel` | object | Yes | One parcel per order. |
| `additional` | object | No | Optional extras. Omitted or null flags mean not enabled. |
| `origin.business_name` | string | No | Maximum 100 characters. Letters, spaces, period, comma, apostrophe and hyphen only. Empty or null is allowed. Whitespace only is rejected. |
| `origin.first_name` | string | Yes | 2 to 100 characters. Letters, spaces, apostrophe, hyphen and parentheses only. |
| `origin.last_name` | string | Yes | 2 to 100 characters. Letters, spaces, apostrophe, hyphen and parentheses only. |
| `origin.email` | string | No | Valid email, maximum 100 characters. |
| `origin.phone` | string | No | Optional leading `+`, then 10 to 20 digits, spaces, hyphens or parentheses. |
| `destination.business_name` | string | No | Same rules as `origin.business_name`. |
| `destination.first_name` | string | Yes | Same rules as `origin.first_name`. |
| `destination.last_name` | string | Yes | Same rules as `origin.last_name`. |
| `destination.email` | string | Yes | Valid email, maximum 100 characters. |
| `destination.phone` | string | Yes | Same rules as `origin.phone`. |
| `*.address.line1` | string | Yes | Street address. |
| `*.address.line2` | string | No | Optional address line. |
| `*.address.suburb` | string | Yes | Suburb. |
| `*.address.state` | string | Yes | One of {STATES}. |
| `*.address.postcode` | string | Yes | 4 to 6 digits. For Australian addresses use the real four-digit postcode and keep leading zeroes. |
| `*.address.country` | string | Yes | Exactly `AU`, in uppercase. |
| `parcel.weight_kg` | number | Yes | Actual weight in kilograms. Greater than 0. Send a number, not a string. |
| `parcel.length_cm` | number | Yes | Length in centimetres. Greater than 0. |
| `parcel.width_cm` | number | Yes | Width in centimetres. Greater than 0. |
| `parcel.height_cm` | number | Yes | Height in centimetres. Greater than 0. |
| `parcel.value_aud` | number | Conditional | Declared value in AUD. Required and greater than 0 when `additional.parcel_protection` is `true`. |
| `parcel.content_type` | string | Yes | One of the content types below, in uppercase. |
| `additional.signature_on_delivery` | boolean | No | Ask for a signature on delivery. Default `false`. |
| `additional.parcel_protection` | boolean | No | Add parcel protection. Needs `parcel.value_aud`. Default `false`. |

### Weight limit

The order is accepted only when its applicable weight is 22 kg or less. The applicable weight is the greater of the actual weight and the cubic weight.

```
Cubic weight (kg) = length (m) x width (m) x height (m) x 250
Applicable weight (kg) = MAX(actual weight, cubic weight)
```

Each dimension is converted to metres and rounded to four decimal places before it is multiplied. A 5 kg parcel that is 60 x 50 x 40 cm has a cubic weight of 30 kg, so it is rejected.

### Content types

| Value | Description |
| --- | --- |
{content_type_table()}

## Response

On success the API returns HTTP `201` with the booking, the price and the label. Every response has a `request_id`. Quote it when you contact support.

| Field | Meaning |
| --- | --- |
| `data.booking_id` | The booking ID. Use it to request a pickup. |
| `data.reference` | Your reference. |
| `data.tracking_number` | The tracking number. |
| `data.carrier` | The carrier code. |
| `data.parcel.applicable_weight_kg` | The weight used for pricing. |
| `data.price.base_rate` | Base rate before add-ons and surcharges. |
| `data.price.addons[]` | Each add-on you asked for, with its `code`, `name` and `amount`. |
| `data.price.surcharges[]` | Fuel surcharge and GST. GST includes the add-ons. |
| `data.price.total` | Total price in AUD. |
| `data.label.format` / `size` | Label format and size, for example `PDF` and `4x6`. |
| `data.label.url` | Link to download the label. |
| `data.label.base64` | The label as Base64. `null` unless you send `format=BASE64`. |

### Add-ons

If you ask for an add-on that is not available for the carrier, lane or value, the order is **not** created without it. The API returns `422` with `SIGNATURE_ON_DELIVERY_NOT_AVAILABLE` or `PARCEL_PROTECTION_NOT_AVAILABLE`.

## Errors

Every error uses the same envelope. Check the HTTP status first, then read `data.errors[]`. Each error has a `field`, a machine-readable `code` and a `message`. Show the `message` to a person and branch on the `code` in your code. Do not rely on the order of errors.

| HTTP | When |
| --- | --- |
| 400 | The request is not valid. All field errors are returned together. Fix them and send the request again. |
| 401 | The Bearer token is missing, expired or unreadable. |
| 403 | Your client is not allowed to act for the `Customer-Client-Id`. |
| 409 | The `Idempotency-Key` was used with a different request, or the tracking number already exists. |
| 422 | The request is valid, but an add-on or the carrier is not available for this order. |
| 500 / 503 | A server error. Retry with an increasing delay, and quote the `request_id` if it continues. |

The examples on the right show the main responses. The Postman collection has an example for every validation rule."""

PICKUP_DESC = """Request a pickup for an order you already created with **Create an Order and Label**. The carrier collects the parcel on the date you choose, from the order's origin address or from the `pickup_location` you send.

## Request

`POST /v1/pickups`

### Headers

| Header | Required | Value | Description |
| --- | --- | --- | --- |
| `Authorization` | Yes | `Bearer {access_token}` | Access token from **Authentication > Generate Token**. |
| `Customer-Client-Id` | Yes | Customer client ID | The customer client that owns the order. |
| `Idempotency-Key` | No | UUID | Makes the call safe to retry. Send the same key only when you repeat the identical request. |
| `Content-Type` | Yes | `application/json` | The body is JSON. |

## Request body

| Field | Type | Required | Rules |
| --- | --- | --- | --- |
| `booking_id` | string | Yes | The `data.booking_id` returned by **Create an Order and Label**. |
| `tracking_number` | string | Yes | The order's tracking number. Letters and digits only. It must belong to the booking. |
| `pickup_date` | string | Yes | A real date and time in ISO 8601 with an offset, for example `2026-12-15T00:00:00+11:00`. It cannot be in the past, on a weekend or on a holiday. |
| `pickup_location` | object | No | Where the carrier collects the parcel. Leave it out (or send `null`) to collect from the order origin. See **Collect from a different location**. |
| `pickup_location.address` | object | Yes, when `pickup_location` is sent | The collection address. |
| `pickup_location.address.line1` | string | Yes | Street address. |
| `pickup_location.address.line2` | string | No | Optional address line. |
| `pickup_location.address.suburb` | string | Yes | Suburb. |
| `pickup_location.address.state` | string | Yes | One of NSW, VIC, QLD, WA, SA, TAS, NT, ACT. It must be the same state as the order origin. |
| `pickup_location.address.postcode` | string | Yes | 4 to 6 digits. For Australian addresses use the real four-digit postcode and keep leading zeroes. |
| `pickup_location.address.country` | string | Yes | Exactly `AU`, in uppercase. |
| `pickup_location.first_name` | string | No | 2 to 100 characters. Letters, spaces, apostrophe, hyphen and parentheses only. Send it together with `last_name`. |
| `pickup_location.last_name` | string | No | 2 to 100 characters. Letters, spaces, apostrophe, hyphen and parentheses only. Send it together with `first_name`. |
| `pickup_location.business_name` | string | No | Maximum 100 characters. Letters, spaces, period, comma, apostrophe and hyphen only. Whitespace only is rejected. |
| `pickup_location.email` | string | No | Valid email, maximum 100 characters. |
| `pickup_location.phone` | string | No | Optional leading `+`, then 10 to 20 digits, spaces, hyphens or parentheses. |

### Collect from a different location

Send `pickup_location` when the parcel is not at the order's origin address, for example at a warehouse.

- Only `pickup_location.address` is required. Contact fields you leave out (or send as `null`) are taken from the order origin. Send `first_name` and `last_name` together.
- The pickup location must be in the same state as the order origin.
- We check that the order's carrier can collect from the pickup location and deliver to the order's destination. If it cannot, the API returns `422 PICKUP_LOCATION_NOT_SERVICEABLE`.
- The pickup date rules (past, weekend, holiday) use the pickup location's state.
- The order itself does not change: its origin, label and price stay the same, and no new quote is returned.

## Response

On success the API returns HTTP `201`.

| Field | Meaning |
| --- | --- |
| `data.pickup_id` | The pickup ID. |
| `data.booking_id` | The booking ID. |
| `data.tracking_number` | The tracking number. |
| `data.pickup_date` | The confirmed pickup date. |
| `data.estimated_delivery_days` | The estimated number of days to deliver. |
| `data.pickup_location` | Where the carrier collects the parcel: the `pickup_location` you sent, with missing contact fields taken from the order origin, or the order origin when you sent none. |

## Errors

Pickup errors use the same envelope and `data.errors[]` format as **Create an Order and Label**.

| HTTP | When |
| --- | --- |
| 400 | A field is missing or wrong, the tracking number does not belong to the booking, or the pickup location is in a different state from the order origin. |
| 401 | The Bearer token is missing, expired or unreadable. |
| 403 | Your client is not allowed to act for the `Customer-Client-Id`. |
| 404 | No order exists for the `booking_id`. |
| 409 | A pickup was already requested for the booking, or the `Idempotency-Key` was used with a different request. |
| 422 | The order's carrier cannot collect from the `pickup_location` (`PICKUP_LOCATION_NOT_SERVICEABLE`). |
| 500 / 503 | A server error. Retry with an increasing delay, and quote the `request_id` if it continues. |"""

FOLDER_DESC = """Create an order with a carrier, get its label, and ask for a pickup. This is the carrier management module.

Use this flow:

1. **Authentication > Generate Token** to get a Bearer token.
2. **Create an Order and Label** to book the order and get the label. Postman saves `booking_id` and `tracking_number` for you.
3. **Create Pickup Request** to book the collection.

Both requests send a `Customer-Client-Id` header. Add an `Idempotency-Key` header to make retries safe."""

COLLECTION_DESC = """# PARCELPOINT GO API - Create Order

A ready-to-run collection for the carrier management module of the **PARCELPOINT GO API**. It creates an order with a carrier, returns the shipping label, and books a pickup.

## Set up

1. Import this collection and the **PARCELPOINT GO API - Environment**.
2. Select the environment. Fill in `base_url`, `client_id`, `client_secret` and `customer_client_id` in the **Current value** column.
3. Run **Authentication > Generate Token**. The token is saved for you.

## Flow

`Generate Token` > `Create an Order and Label` > `Create Pickup Request`

Create an Order and Label saves `order_booking_id` and `order_tracking_number` in the environment. Create Pickup Request reads them.

## What is inside

| Request | Method and path | Purpose |
| --- | --- | --- |
| Generate Token | `POST /v2/oauth/token` | Get a Bearer token. |
| Create an Order and Label | `POST /v1/labels` | Create an order and get its label. |
| Create Pickup Request | `POST /v1/pickups` | Book a pickup for the order. |

Every request has saved example responses: successful results, every validation error, and the 401, 403, 404, 409, 422, 500 and 503 responses.

## Validation

Create an Order and Label checks the same rules as **Create Shipments**: names, email, phone, address, postcode, country, parcel size and weight, content type and declared value. It also enforces the 22 kg applicable-weight limit. A `400` response lists every failed field together.

## Error format

```json
{
  "timestamp": "2026-12-09T10:15:30",
  "request_id": "6f1c2a8e-4b1d-4f7a-9a51-1c2b3d4e5f60",
  "status_code": 400,
  "message": "Order validation failed",
  "data": {
    "reference": "HB2-ORD-100045",
    "errors": [
      {
        "field": "destination.address.postcode",
        "code": "INVALID_DESTINATION_POSTCODE_FORMAT",
        "message": "destination.address.postcode: Invalid postcode."
      }
    ]
  }
}
```"""
