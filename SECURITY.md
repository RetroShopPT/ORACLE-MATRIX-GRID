# Security policy

This is experimental software, not a production security boundary. Do not use the network worker for private workloads, arbitrary shell execution or untrusted code. Test on authorized machines only. Keep TLS private keys, individual node HMAC keys, credentials and local data out of Git and shared storage. Restrict connectivity to explicitly authorized peers using private networking and ACLs; never expose the prototype to the public Internet. Use least privilege and isolated working directories.

Report suspected vulnerabilities privately through GitHub's private vulnerability reporting if available; otherwise contact the maintainers privately without posting credentials, exploit details or personal data in public issues. Revoke exposed keys immediately. Review model and dependency licenses separately. No warranty or security guarantees are provided.

The community build uses separate state paths and service identifiers. Automatic monitoring routines, external calls, training and maintenance are not started by installation. Resource gates must not be bypassed. Do not use the maintenance utilities without reviewing their exact scope and preserving unrelated work.
