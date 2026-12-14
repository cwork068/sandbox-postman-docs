"""Build the Create Order folder for Postman (main + standalone collection), the environment, and OpenAPI.

Run from anywhere: python tools/create-order/co_build.py [repo_root]
(repo_root defaults to the folder two levels above this file.)
Writes only: postman/*.json and fern/openapi.json (the Create Order paths, tags and schemas are replaced;
everything else in those files is left as it is). Safe to run again.
"""
import copy
import json
import os
import re
import sys
from collections import OrderedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import co_content as C

REPO = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
STATUS_TEXT = {200: "OK", 201: "Created", 400: "Bad Request", 401: "Unauthorized", 403: "Forbidden",
               404: "Not Found", 409: "Conflict", 422: "Unprocessable Entity", 429: "Too Many Requests",
               500: "Internal Server Error", 503: "Service Unavailable"}


def lines(text):
    return text


# ------------------------------------------------------------------ Postman pieces
def pm_headers(customer=True, idem=True, drop=None):
    h = []
    if customer and drop != "Customer-Client-Id":
        h.append({"key": "Customer-Client-Id", "value": "{{customer_client_id}}",
                  "description": "Required. The customer client the request is made for."})
    if idem:
        h.append({"key": "Idempotency-Key", "value": "{{$guid}}",
                  "description": "Optional. A UUID that makes the call safe to retry. Reuse the same key only to repeat the identical request."})
    h.append({"key": "Content-Type", "value": "application/json"})
    h.append({"key": "Accept", "value": "application/json"})
    return h


def example_headers(h):
    out = []
    for x in h:
        v = x["value"].replace("{{customer_client_id}}", "CUST-100045").replace("{{$guid}}", "3f6c1d2e-8a4b-4c7d-9e10-2b3c4d5e6f70")
        out.append({"key": x["key"], "value": v, "type": "text"})
    return out


def pm_url(path, query):
    """query: list of (key, value, disabled?)"""
    raw = "{{base_url}}" + path
    qs = "&".join(f"{k}={v}" for k, v, d in query if not d)
    if qs:
        raw += "?" + qs
    u = {"raw": raw, "host": ["{{base_url}}"], "path": path.strip("/").split("/")}
    if query:
        u["query"] = [{"key": k, "value": v, **({"disabled": True} if d else {})} for k, v, d in query]
    return u


AUTH = {"type": "bearer", "bearer": [{"key": "token", "value": "{{token}}", "type": "string"}]}


def pm_response(name, http, body, orig_request, extra_headers=None):
    h = [{"key": "Content-Type", "value": "application/json"},
         {"key": "Cache-Control", "value": "no-store"},
         {"key": "X-Content-Type-Options", "value": "nosniff"}]
    return {"name": f"{http} - {name}", "originalRequest": orig_request, "status": C.STATUS_TEXT[http] if hasattr(C, "STATUS_TEXT") else STATUS_TEXT[http],
            "code": http, "_postman_previewlanguage": "json", "header": h, "cookie": [],
            "body": json.dumps(body, indent=2, ensure_ascii=False) if not isinstance(body, str) else body}


ORDER_TEST = [
    "const code = pm.response.code;",
    "let data = null;",
    "try { data = pm.response.json(); } catch (error) { }",
    "pm.test('Status is 201 or a documented error', function () {",
    "  pm.expect([201, 400, 401, 403, 409, 422, 500, 503]).to.include(code);",
    "});",
    "if (code === 201 && data && data.data) {",
    "  pm.test('Order has a booking ID, tracking number and label', function () {",
    "    pm.expect(data.data.booking_id).to.be.a('string');",
    "    pm.expect(data.data.tracking_number).to.be.a('string');",
    "    pm.expect(data.data.label).to.be.an('object');",
    "  });",
    "  pm.environment.set('order_booking_id', data.data.booking_id);",
    "  pm.environment.set('order_tracking_number', data.data.tracking_number);",
    "}",
]
PICKUP_TEST = [
    "const code = pm.response.code;",
    "pm.test('Status is 201 or a documented error', function () {",
    "  pm.expect([201, 400, 401, 403, 404, 409, 422, 500, 503]).to.include(code);",
    "});",
    "if (code === 201) {",
    "  const data = pm.response.json().data;",
    "  pm.test('Pickup has an ID and a date', function () {",
    "    pm.expect(data.pickup_id).to.be.a('string');",
    "    pm.expect(data.pickup_date).to.be.a('string');",
    "  });",
    "}",
]


def order_body_for_postman():
    b = C.base_order()
    b["reference"] = "{{order_reference}}"
    b["tracking_number"] = "{{order_tracking_number}}"
    return b


def swap_vars(b):
    return b  # example requests keep the literal sample values


def build_order_item():
    req_query = [("format", "BASE64", True)]
    headers = pm_headers()
    body_text = C.body_json(order_body_for_postman())
    # Postman variables are quoted strings in JSON; keep them as plain text in the raw body.
    request = {"auth": AUTH, "method": "POST", "header": headers,
               "body": {"mode": "raw", "raw": body_text, "options": {"raw": {"language": "json"}}},
               "url": pm_url("/v1/labels", req_query),
               "description": "# Create an Order and Label\n\n" + C.ORDER_DESC}
    responses = []

    def orig(body_obj, query=None, drop_header=None, raw=None, desc="", set_header=None):
        q = query if query is not None else []
        hdrs = example_headers(pm_headers(drop=drop_header))
        for h in hdrs:
            if set_header and h["key"] in set_header:
                h["value"] = set_header[h["key"]]
        return {"auth": AUTH, "method": "POST", "header": hdrs,
                "body": {"mode": "raw", "raw": raw if raw is not None else C.body_json(body_obj),
                         "options": {"raw": {"language": "json"}}},
                "url": pm_url("/v1/labels", q), **({"description": desc} if desc else {})}

    # --- success
    responses.append(pm_response("Order created", 201, C.order_ok(C.price_basic()), orig(C.base_order(),
                      desc="Order created with a PDF label link.")))
    b = C.base_order()
    b["additional"] = {"signature_on_delivery": True, "parcel_protection": True}
    b["parcel"]["value_aud"] = 500
    responses.append(pm_response("Order created with add-ons", 201, C.envelope(201, "Order created", {
        **C.order_ok(C.price_addons())["data"], "parcel": {"applicable_weight_kg": 1.5}}), orig(b,
        desc="Signature on delivery and parcel protection requested. Each add-on appears in price.addons.")))
    responses.append(pm_response("Order created with Base64 label", 201,
                                 C.order_ok(C.price_basic(), base64="JVBERi0xLjQKJcfsj6IKNSAwIG9iago8PC9MZW5ndGggNiAwIFIvRmlsdGVyIC9GbGF0ZURlY29kZT4+CnN0cmVhbQp4nO1d..."),
                                 orig(C.base_order(), query=[("format", "BASE64", False)],
                                      desc="format=BASE64 returns the label in data.label.base64. The value is truncated here.")))
    # --- validation errors
    for case in C.order_cases():
        bb = case["mutate"](C.base_order())
        responses.append(pm_response(case["name"], 400, case["response"], orig(bb)))
    # --- other errors
    for o in C.order_other_errors():
        q = []
        for k, v in (o["query"] or {}).items():
            if v is not None:
                q.append((k, v, False))
        raw = None
        bb = C.base_order()
        if o["name"] == "Malformed JSON":
            raw = '{\n  "carrier_code": "YTO",\n  "reference": "HB2-ORD-100045",\n'
        elif o["mutate"]:
            bb = o["mutate"](bb)
        responses.append(pm_response(o["name"], o["http"], o["response"],
                                     orig(bb, query=q, drop_header=o["drop_header"], raw=raw, desc=o["note"],
                                          set_header=o["set_header"])))
    item = {"name": "Create an Order and Label", "event": [{"listen": "test", "script": {"type": "text/javascript", "exec": ORDER_TEST}}],
            "request": request, "response": responses}
    return item


def build_pickup_item():
    body = {"booking_id": "{{order_booking_id}}", "tracking_number": "{{order_tracking_number}}",
            "pickup_date": "{{order_pickup_date}}"}
    request = {"auth": AUTH, "method": "POST", "header": pm_headers(),
               "body": {"mode": "raw", "raw": C.body_json(body), "options": {"raw": {"language": "json"}}},
               "url": pm_url("/v1/pickups", []),
               "description": "# Create Pickup Request\n\n" + C.PICKUP_DESC}

    def orig(body_obj, raw=None, drop_header=None, desc=""):
        return {"auth": AUTH, "method": "POST", "header": example_headers(pm_headers(drop=drop_header)),
                "body": {"mode": "raw", "raw": raw if raw is not None else C.body_json(body_obj),
                         "options": {"raw": {"language": "json"}}},
                "url": pm_url("/v1/pickups", []), **({"description": desc} if desc else {})}

    responses = []
    for name, mutate, resp in C.pickup_success_cases():
        bb = mutate(C.base_pickup()) if mutate else C.base_pickup()
        responses.append(pm_response(name, 201, resp, orig(bb)))
    for c in C.pickup_cases():
        raw = None
        bb = C.base_pickup()
        if c["name"] == "Malformed JSON":
            raw = '{\n  "booking_id": "PG000104512",\n'
        elif c["mutate"]:
            bb = c["mutate"](bb)
        responses.append(pm_response(c["name"], c["http"], c["response"],
                                     orig(bb, raw=raw, drop_header=c["drop_header"], desc=c["note"])))
    return {"name": "Create Pickup Request",
            "event": [{"listen": "test", "script": {"type": "text/javascript", "exec": PICKUP_TEST}}],
            "request": request, "response": responses}


def build_folder():
    return {"name": "Create Order", "description": C.FOLDER_DESC,
            "item": [build_order_item(), build_pickup_item()]}


# ------------------------------------------------------------------ write Postman files
def write_json(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def main():
    mpath = f"{REPO}/postman/parcelpoint-go-api.postman_collection.json"
    main_c = json.load(open(mpath, encoding="utf-8"))
    main_c["item"] = [f for f in main_c["item"] if f["name"] != "Create Order"]
    main_c["item"].append(build_folder())
    write_json(mpath, main_c)

    auth_folder = copy.deepcopy(main_c["item"][0])
    assert auth_folder["name"] == "Authentication"
    standalone = {
        "info": {"_postman_id": "5c0d8f4a-3e21-4b79-9a64-7d1e2b3c4f50",
                 "name": "PARCELPOINT GO API - Create Order",
                 "description": C.COLLECTION_DESC,
                 "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"},
        "item": [auth_folder, build_folder()],
        "auth": copy.deepcopy(main_c["auth"]),
        "variable": [
            {"key": "base_url", "value": "https://your-api-host.example.com",
             "description": "API base URL supplied by PARCELPOINT GO for your environment. No trailing slash."},
            {"key": "client_id", "value": "YOUR_CLIENT_ID", "description": "OAuth client ID issued by PARCELPOINT GO."},
            {"key": "client_secret", "value": "YOUR_CLIENT_SECRET", "description": "OAuth client secret. Keep it confidential."},
            {"key": "token", "value": "YOUR_ACCESS_TOKEN", "description": "Set by Generate Token."},
            {"key": "customer_client_id", "value": "YOUR_CUSTOMER_CLIENT_ID",
             "description": "Sent as Customer-Client-Id. The customer client the orders are created for."},
            {"key": "order_reference", "value": "HB2-ORD-100045", "description": "Your reference for the order."},
            {"key": "order_tracking_number", "value": "HB2T000100045",
             "description": "Tracking number for the order. Letters and digits only. Must be unique, so change it for each new order."},
            {"key": "order_booking_id", "value": "", "description": "Set by Create Order. Used by Create Pickup Request."},
            {"key": "order_pickup_date", "value": "2026-12-15T00:00:00+11:00",
             "description": "Pickup date and time in ISO 8601 with an offset. Not in the past, on a weekend or on a holiday."},
        ],
    }
    write_json(f"{REPO}/postman/parcelpoint-go-create-order.postman_collection.json", standalone)

    # also add the same variables to the main collection (kept unique)
    have = {v["key"] for v in main_c["variable"]}
    for v in standalone["variable"]:
        if v["key"] not in have:
            main_c["variable"].append(v)
    write_json(mpath, main_c)

    epath = f"{REPO}/postman/parcelpoint-go-api.postman_environment.json"
    env = json.load(open(epath, encoding="utf-8"))
    have = {v["key"] for v in env["values"]}
    for key, val, typ in [("customer_client_id", "", "default"), ("order_reference", "HB2-ORD-100045", "default"),
                          ("order_tracking_number", "HB2T000100045", "default"), ("order_booking_id", "", "default"),
                          ("order_pickup_date", "2026-12-15T00:00:00+11:00", "default")]:
        if key not in have:
            env["values"].append({"key": key, "value": val, "type": typ, "enabled": True})
    write_json(epath, env)
    return main_c


# ------------------------------------------------------------------ OpenAPI
def S(t, **kw):
    return {"type": t, **kw}


def schemas():
    address = {"type": "object", "required": ["line1", "suburb", "state", "postcode", "country"], "properties": {
        "line1": S("string", description="Street address.", example="1 George St"),
        "line2": S("string", nullable=True, description="Optional address line.", example="Level 2"),
        "suburb": S("string", example="SYDNEY"),
        "state": S("string", description="One of NSW, VIC, QLD, WA, SA, TAS, NT or ACT.", example="NSW"),
        "postcode": S("string", pattern="^[0-9]{4,6}$", description="4 to 6 digits. Keep leading zeroes.", example="2000"),
        "country": S("string", description="Exactly `AU`, in uppercase.", example="AU"),
    }}

    def party(email_required, desc):
        req = ["first_name", "last_name", "address"] + (["email", "phone"] if email_required else [])
        return {"type": "object", "description": desc, "required": req, "properties": {
            "business_name": S("string", nullable=True, maxLength=100,
                               description="Letters, spaces, period, comma, apostrophe and hyphen only. Whitespace only is rejected.",
                               example="Acme Pty Ltd"),
            "first_name": S("string", minLength=2, maxLength=100,
                            description="Letters, spaces, apostrophe, hyphen and parentheses only.", example="Jane"),
            "last_name": S("string", minLength=2, maxLength=100,
                           description="Letters, spaces, apostrophe, hyphen and parentheses only.", example="Doe"),
            "email": S("string", format="email", maxLength=100, example="jane@acme.com.au"),
            "phone": S("string", maxLength=20,
                       description="Optional leading `+`, then 10 to 20 digits, spaces, hyphens or parentheses.",
                       example="0412345678"),
            "address": {"$ref": "#/components/schemas/OrderAddress"},
        }}

    parcel = {"type": "object", "required": ["weight_kg", "length_cm", "width_cm", "height_cm", "content_type"], "properties": {
        "weight_kg": S("number", exclusiveMinimum=True, minimum=0, description="Actual weight in kilograms. Greater than 0.", example=1.5),
        "length_cm": S("number", exclusiveMinimum=True, minimum=0, description="Length in centimetres. Greater than 0.", example=20),
        "width_cm": S("number", exclusiveMinimum=True, minimum=0, description="Width in centimetres. Greater than 0.", example=15),
        "height_cm": S("number", exclusiveMinimum=True, minimum=0, description="Height in centimetres. Greater than 0.", example=10),
        "value_aud": S("number", description="Declared value in AUD. Required and greater than 0 when `additional.parcel_protection` is `true`.", example=50.0),
        "content_type": S("string", description="What is in the parcel. One of " + ", ".join(f"`{v}`" for v, _ in C.CONTENT_TYPES) + ".", example="CLOTHING_APPAREL"),
    }}
    additional = {"type": "object", "properties": {
        "signature_on_delivery": S("boolean", default=False, description="Ask for a signature on delivery."),
        "parcel_protection": S("boolean", default=False, description="Add parcel protection. Needs `parcel.value_aud`."),
    }}
    order_request = {"type": "object", "required": ["origin", "destination", "parcel"], "properties": {
        "carrier_code": S("string", description="Optional. The carrier that delivers the order. Send it to choose a specific carrier.", example="YTO"),
        "reference": S("string", description="Your own reference. Returned in the response and in every error.", example="HB2-ORD-100045"),
        "tracking_number": S("string", pattern="^[A-Za-z0-9]+$", description="Optional. Letters and digits only. Must be unique. The tracking number is returned in `data.tracking_number`.", example="HB2T000100045"),
        "origin": {"$ref": "#/components/schemas/OrderOrigin"},
        "destination": {"$ref": "#/components/schemas/OrderDestination"},
        "parcel": {"$ref": "#/components/schemas/OrderParcel"},
        "additional": {"$ref": "#/components/schemas/OrderAdditional"},
    }}
    charge = {"type": "object", "properties": {"code": S("string", example="FUEL"), "name": S("string", example="Fuel Surcharge"),
                                                "amount": S("string", example="4.76")}}
    order_response = {"type": "object", "properties": {
        "timestamp": S("string", example=C.TS), "request_id": S("string", example=C.REQ_ID),
        "status_code": S("integer", example=201), "message": S("string", example="Order created"),
        "data": {"type": "object", "properties": {
            "booking_id": S("string", example=C.BOOKING), "reference": S("string", example=C.REF),
            "tracking_number": S("string", example=C.TRACK), "carrier": S("string", example="YTO"),
            "parcel": {"type": "object", "properties": {"applicable_weight_kg": S("number", example=1.5)}},
            "price": {"type": "object", "properties": {
                "currency": S("string", example="AUD"), "base_rate": S("string", example="9.52"),
                "addons": {"type": "array", "items": {"$ref": "#/components/schemas/OrderCharge"}},
                "surcharges": {"type": "array", "items": {"$ref": "#/components/schemas/OrderCharge"}},
                "total": S("string", example="15.71")}},
            "label": {"type": "object", "properties": {
                "format": S("string", example="PDF"), "size": S("string", example="4x6"),
                "url": S("string", description="Link to download the label."),
                "base64": S("string", nullable=True, description="The label as Base64. `null` unless you send `format=BASE64`.")}}}}}}
    pickup_loc_schema = {"type": "object", "nullable": True, "description": "Where the carrier collects the parcel. Leave it out to collect from the order origin. Must be in the same state as the order origin. Only `address` is required; contact fields you leave out are taken from the order origin.",
                         "required": ["address"], "properties": {
        "address": {"$ref": "#/components/schemas/OrderAddress"},
        "first_name": S("string", description="2 to 100 characters. Send together with `last_name`.", example="Sam"),
        "last_name": S("string", description="2 to 100 characters. Send together with `first_name`.", example="Perera"),
        "business_name": S("string", description="Maximum 100 characters.", example="Acme Warehouse"),
        "email": S("string", description="Valid email, maximum 100 characters.", example="warehouse@acme.com.au"),
        "phone": S("string", description="Optional leading +, then 10 to 20 digits, spaces, hyphens or parentheses.", example="0412000111")}}
    pickup_request = {"type": "object", "required": ["booking_id", "tracking_number", "pickup_date"], "properties": {
        "booking_id": S("string", description="The `data.booking_id` returned by Create Order.", example=C.BOOKING),
        "tracking_number": S("string", pattern="^[A-Za-z0-9]+$", description="The order's tracking number. Must belong to the booking.", example=C.TRACK),
        "pickup_date": S("string", format="date-time", description="ISO 8601 date and time with an offset. Not in the past, on a weekend or on a holiday.",
                         example="2026-12-15T00:00:00+11:00"),
        "pickup_location": pickup_loc_schema}}
    pickup_response = {"type": "object", "properties": {
        "timestamp": S("string", example=C.TS_PICKUP), "request_id": S("string"), "status_code": S("integer", example=201),
        "message": S("string", example="Pickup requested"),
        "data": {"type": "object", "properties": {
            "pickup_id": S("string", example="PU000000871"), "booking_id": S("string", example=C.BOOKING),
            "tracking_number": S("string", example=C.TRACK), "pickup_date": S("string", example="2026-12-15T00:00:00+11:00"),
            "estimated_delivery_days": S("integer", example=4),
            "pickup_location": {"type": "object", "description": "Where the carrier collects the parcel. Your `pickup_location` with missing contact fields taken from the order origin, or the order origin when you sent none.",
                                "properties": {
                "business_name": S("string", nullable=True, example="Acme Pty Ltd"), "first_name": S("string", example="Jane"),
                "last_name": S("string", example="Doe"), "email": S("string", nullable=True, example="jane@acme.com.au"),
                "phone": S("string", nullable=True, example="0412345678"),
                "address": {"$ref": "#/components/schemas/OrderAddress"}}}}}}}
    error_item = {"type": "object", "properties": {
        "field": S("string", description="The field path. Empty when the error is not about one field.", example="destination.address.postcode"),
        "code": S("string", description="A stable code to branch on in your code.", example="INVALID_DESTINATION_POSTCODE_FORMAT"),
        "message": S("string", description="A readable message.", example="destination.address.postcode: Invalid postcode.")}}
    error_resp = {"type": "object", "properties": {
        "timestamp": S("string", example=C.TS), "request_id": S("string", example=C.REQ_ID),
        "status_code": S("integer", example=400), "message": S("string", example="Order validation failed"),
        "data": {"type": "object", "nullable": True, "properties": {
            "reference": S("string", description="Your reference, when the request had one.", example=C.REF),
            "booking_id": S("string", description="The booking ID, on pickup errors."),
            "errors": {"type": "array", "items": {"$ref": "#/components/schemas/OrderErrorItem"}}}}}}
    return OrderedDict([
        ("OrderAddress", address),
        ("OrderOrigin", party(False, "Sender contact and address.")),
        ("OrderDestination", party(True, "Recipient contact and address. Email and phone are required.")),
        ("OrderParcel", parcel), ("OrderAdditional", additional), ("OrderRequest", order_request),
        ("OrderCharge", charge), ("OrderResponse", order_response),
        ("PickupRequest", pickup_request), ("PickupResponse", pickup_response),
        ("OrderErrorItem", error_item), ("OrderErrorResponse", error_resp)])


def slug(s, used):
    base = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "example"
    key, i = base, 2
    while key in used:
        key = f"{base}-{i}"
        i += 1
    used.add(key)
    return key


def examples_for(pairs):
    used, out = set(), OrderedDict()
    for label, value in pairs:
        out[slug(label, used)] = {"summary": label, "value": value}
    return out


def ref(name):
    return {"$ref": f"#/components/schemas/{name}"}


def common_params(with_format):
    p = []
    if with_format:
        p.append({"name": "format", "in": "query", "required": False,
                  "description": "Send `BASE64` to also receive the label as Base64 in `data.label.base64`.",
                  "schema": {"type": "string", "enum": ["BASE64"]}})
    p.append({"name": "Customer-Client-Id", "in": "header", "required": True,
              "description": "The customer client the request is made for.", "schema": {"type": "string"}, "example": "CUST-100045"})
    p.append({"name": "Idempotency-Key", "in": "header", "required": False,
              "description": "A UUID that makes the call safe to retry. Send the same key only to repeat the identical request.",
              "schema": {"type": "string", "format": "uuid"}, "example": "3f6c1d2e-8a4b-4c7d-9e10-2b3c4d5e6f70"})
    return p


REASON = {201: "Created", 400: "Bad request", 401: "Unauthorized", 403: "Forbidden", 404: "Not found", 409: "Conflict",
          422: "Unprocessable entity", 429: "Too many requests", 500: "Internal server error", 503: "Service unavailable"}


def resp_block(by_code):
    out = OrderedDict()
    for code in sorted(by_code):
        entry = {"description": REASON[code], "content": {"application/json": {
            "schema": ref("OrderErrorResponse"), "examples": examples_for(by_code[code])}}}
        out[str(code)] = entry
    return out


OA_KEEP_400 = {"carrier_code unknown", "origin.first_name missing", "destination.address.postcode invalid",
               "parcel.weight_kg zero", "Applicable weight above 22 kg (cubic weight)", "multiple validation errors"}
OA_KEEP_OTHER = {"Missing or unreadable Bearer token", "Customer client not permitted",
                 "Idempotency-Key reused with a different request", "Signature on delivery not available",
                 "Parcel protection not available", "Carrier not available for this lane",
                 "Internal server error"}


def build_openapi():
    # order
    by = {}
    req_ex = [("Order created", C.base_order())]
    b2 = C.base_order()
    b2["additional"] = {"signature_on_delivery": True, "parcel_protection": True}
    b2["parcel"]["value_aud"] = 500
    req_ex.append(("Order created with add-ons", b2))
    req_ex.append(("Order created with Base64 label", C.base_order()))
    for c in C.order_cases():
        if c["name"] not in OA_KEEP_400:
            continue
        by.setdefault(400, []).append((c["name"], c["response"]))
        req_ex.append((c["name"], c["mutate"](C.base_order())))
    for o in C.order_other_errors():
        if o["name"] not in OA_KEEP_OTHER:
            continue
        by.setdefault(o["http"], []).append((o["name"], o["response"]))
        req_ex.append((o["name"], o["mutate"](C.base_order()) if o["mutate"] else C.base_order()))
    order_resp = resp_block(by)
    order_resp["201"] = {"description": "Created", "content": {"application/json": {
        "schema": ref("OrderResponse"), "examples": examples_for([
            ("Order created", C.order_ok(C.price_basic())),
            ("Order created with add-ons", C.order_ok(C.price_addons())),
            ("Order created with Base64 label", C.order_ok(C.price_basic(), base64="JVBERi0xLjQKJcfsj6IKNSAwIG9iago8PC9MZW5ndGggNiAwIFIvRmlsdGVyIC9GbGF0ZURlY29kZT4+CnN0cmVhbQp4nO1d..."))])}}}
    order_resp = OrderedDict(sorted(order_resp.items(), key=lambda kv: int(kv[0])))
    order_op = OrderedDict([
        ("tags", ["Create Order"]), ("summary", "Create an Order and Label"), ("operationId", "createAnOrderAndLabel"),
        ("description", C.ORDER_DESC.split("\n## Request\n")[0] + "\n" + "## Request\n" + C.ORDER_DESC.split("\n## Request\n", 1)[1]
         .replace("`POST /v1/labels[?format=BASE64]`\n\n", "", 1)),
        ("parameters", common_params(True)),
        ("requestBody", {"required": True, "content": {"application/json": {"schema": ref("OrderRequest"), "examples": examples_for(req_ex)}}}),
        ("responses", order_resp)])
    # pickup
    byp = {}
    preq = []
    ok_pairs = []
    for name, mutate, resp in C.pickup_success_cases():
        ok_pairs.append((name, resp))
        preq.append((name, mutate(C.base_pickup()) if mutate else C.base_pickup()))
    for c in C.pickup_cases():
        if not c["oa"]:
            continue
        byp.setdefault(c["http"], []).append((c["name"], c["response"]))
        if c["name"] == "Malformed JSON":
            continue
        preq.append((c["name"], c["mutate"](C.base_pickup()) if c["mutate"] else C.base_pickup()))
    pick_resp = resp_block(byp)
    pick_resp["201"] = {"description": "Created", "content": {"application/json": {
        "schema": ref("PickupResponse"), "examples": examples_for(ok_pairs)}}}
    pick_resp = OrderedDict(sorted(pick_resp.items(), key=lambda kv: int(kv[0])))
    pick_op = OrderedDict([
        ("tags", ["Create Order"]), ("summary", "Create Pickup Request"), ("operationId", "createPickupRequest"),
        ("description", C.PICKUP_DESC.replace("`POST /v1/pickups`\n\n", "", 1)),
        ("parameters", common_params(False)),
        ("requestBody", {"required": True, "content": {"application/json": {"schema": ref("PickupRequest"), "examples": examples_for(preq)}}}),
        ("responses", pick_resp)])
    return order_op, pick_op


def update_openapi():
    path = f"{REPO}/fern/openapi.json"
    spec = json.load(open(path, encoding="utf-8"), object_pairs_hook=OrderedDict)
    order_op, pick_op = build_openapi()
    spec["paths"].pop("/v1/orders", None)  # the route was renamed to /v1/labels
    spec["paths"]["/v1/labels"] = OrderedDict([("post", order_op)])
    spec["paths"]["/v1/pickups"] = OrderedDict([("post", pick_op)])
    spec["tags"] = [t for t in spec["tags"] if t["name"] != "Create Order"]
    spec["tags"].append({"name": "Create Order", "description": C.FOLDER_DESC})
    spec["components"].setdefault("schemas", OrderedDict()).update(schemas())
    write_json(path, spec)


if __name__ == "__main__":
    main()
    update_openapi()
    print("ok")
