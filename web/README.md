# Local captured-evidence dashboard

The ForgeBench dashboard runs on the local machine and displays the known, checksum-verified Click audit when that audit is available. It labels captured results as captured; opening the page does not run Harbor. Task generation and validation remain CLI workflows.

From the repository root, with Python, Node.js and npm installed:

```sh
cd web
npm ci
npm run build
cd ..
python3 web/server.py
```

Open the loopback address printed by the server. The default evidence location is specific to the original ForgeBenchRuns SSD and the audit is not bundled in this repository. If it is unavailable or fails verification, the dashboard reports that no captured evidence is available; it does not fabricate sample values. The known audit SHA-256 is listed in `trusted-audits.json` and checked by the server. The viewer is a local prototype, not a hosted or multiuser service.

To use an authorized local copy of the known audit at another path, start the server with `python3 web/server.py --audit /absolute/path/to/handoff-audit.json`. The file must still match a trusted SHA-256 and pass the evidence checks. This option reads local evidence only; it does not accept a repository URL or execute the file.

The optional evidence question uses an already-running local model; it can select from bounded evidence components but cannot supply scores or execute arbitrary queries. Manual selection works without a model. The interface has not completed full visual and interaction parity review, and adversarial verifier integrity is outside its scope.
