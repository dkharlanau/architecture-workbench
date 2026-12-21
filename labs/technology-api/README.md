# Local order API

A small synthetic API for practicing Bruno and Postman. Python 3.10+; no external dependencies or credentials.

Run from the repository root:

```sh
python labs/technology-api/server.py
```

In another terminal:

```sh
curl -i http://127.0.0.1:8765/health
curl -i http://127.0.0.1:8765/orders/1001
curl -i http://127.0.0.1:8765/orders/9999
python -m unittest discover -s labs/technology-api -v
```

Expected status codes: 200, 200, 404. Stop the server with Ctrl+C.

## Practice

In Bruno and Postman, create a collection with a base URL variable and these three requests. Assert status and JSON fields; change the order ID and diagnose the failure. Export your collection without secrets. Compare local Git review and team collaboration features using official documentation.

Sources: https://docs.usebruno.com/ and https://learning.postman.com/.

The three unit tests passed, and a local loopback run returned the expected
200, 200 and 404 JSON responses. This is a read-only mock, not SAP or a
production API. Bruno and Postman collections and learner trials remain
unverified.
