# Create Order build scripts

These scripts generate everything for the **Create Order** module (Create Order and Create Pickup Request) from one place.

| File | What it holds |
| --- | --- |
| `co_content.py` | The sample requests, every validation case, every error response, and the documentation text. Edit this to change an example, a rule or a message. |
| `co_build.py` | Builds the Postman folder and the OpenAPI paths from `co_content.py`. |

## Run

```powershell
python tools/create-order/co_build.py
```

It rewrites only the Create Order parts of:

- `postman/parcelpoint-go-api.postman_collection.json` (the "Create Order" folder and its variables)
- `postman/parcelpoint-go-create-order.postman_collection.json` (the separate collection)
- `postman/parcelpoint-go-api.postman_environment.json` (adds the order variables if missing)
- `fern/openapi.json` (the `/v1/orders` and `/v1/pickups` paths, the "Create Order" tag and the `Order*` and `Pickup*` schemas)

Then check the result:

```powershell
cd fern
fern.cmd check
```

## Notes

- The guide `fern/pages/guides/create-an-order.mdx` and the other pages are written by hand. Update them when you change a rule.
- The error codes beyond the three in the carrier-module samples are proposed. Confirm them with the module team.
- Python 3 is needed. There are no other dependencies.
