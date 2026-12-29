# Dedicated iOS simulator leases

On macOS with Xcode and Python 3.9+, run these commands from the installed skill directory. Use only authorized, isolated devices and synthetic data. Replace the fictional identifiers below. Registration requires a shut down, available iOS simulator dedicated to these runs. Keep personal devices out of the pool.

```sh
python3 scripts/simulator.py register 11111111-1111-4111-8111-111111111111
python3 scripts/simulator.py list
python3 scripts/simulator.py run -- python3 test_flow.py
```

The foreground command must target the exact UDID in its BLINKQA_UDID environment variable. It boots the device if needed and waits for all test work to finish. Do not detach workers. The helper locks the device, runs one command, shuts the device down and keeps its data. Use separate devices or reset only authorized test data between unrelated roles.

Use `run --udid ID` for one registered device. By default the helper cannot create devices. With permission, allow a temporary fallback when no matching dedicated device is idle.

```sh
python3 scripts/simulator.py run --allow-temp \
  --type com.apple.CoreSimulator.SimDeviceType.Example \
  --runtime com.apple.CoreSimulator.SimRuntime.iOS-Example \
  -- python3 test_flow.py
```

Use `--fresh` instead of `--allow-temp` only for an authorized clean device. A temporary simulator is deleted on command completion, failure or handled termination. Save evidence externally before exit.

After a crash, check `list`, the active process and the device identity. For an idle journaled temporary device only, run `python3 scripts/simulator.py recover 22222222-2222-4222-8222-222222222222`. Recovery requires the matching local record, device lock, type, name and runtime. Never delete by name or guess ownership if creation was interrupted before journaling. If a dedicated device stayed booted, confirm it is idle before shutting it down manually. Recovery never deletes the registered pool.

Keep ~/.local/state/blinkqa/simulators/ private and outside version control. All runners must use the same account and helper for locking.
