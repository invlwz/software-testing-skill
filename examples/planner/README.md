# Fieldwork traversal fixture

Use an empty, isolated browser profile for each role. Serve this folder on loopback with `python3 -m http.server 8041 --bind 127.0.0.1` and open the root page. Reuse the same origin and profile for that role's follow-up. All task data stays in browser storage. Never use personal data.

Give the explorer the app URL and a goal before disclosing the inventory. Example goals include planning a first session, organizing a growing backlog and recovering from an accidental archive. Keep an independent observer's inventory separate. Record each attempted action, expected and observed result, device, blocker and evidence. An interrupted gesture should be cancelled before pointer release, for example by changing to vertical scrolling. Check for accidental edits as well as pin changes.

After exploration, map observations to the keys in inventory.json. Use one test title per key and device. Attach the matching evidence to that test. Retain extra discoveries separately. Revisit missed reachable actions. Run the normal replay builder and its --check option for evidence and schema validation. Then compare the observed UI paths with the expected device list, including any device absent from the report.

```sh
python3 coverage_check.py /path/to/report.json Phone Tablet
```

The comparison reports missing or unresolved paths and exits nonzero on gaps. A reproduced failure is an exercised path. Code verification, blocked results and missing evidence do not count. A clean comparison alone cannot confirm screenshot contents, complete exploration or a passing product. Inspect evidence and list omitted paths before declaring coverage. Keep runs and profiles outside this directory.
