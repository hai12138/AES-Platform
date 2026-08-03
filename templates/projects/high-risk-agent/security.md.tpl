# Security boundaries (AES high-risk-agent template)

- All state-changing tools require explicit approval.
- No arbitrary shell; no secrets in code; timeouts mandatory.
- Every external call has timeout and failure policy.
