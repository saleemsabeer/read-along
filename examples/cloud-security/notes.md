# Cloud security basics
> A five-minute read-along. Press play and follow the lit line, or tap any line to jump there.

## [IAM] Identity and access

### Who are you, and what may you do?
say: Identity and access. Who are you, and what may you do?
- **Authentication** proves who you are ((passwords, keys, MFA))
  say: Authentication proves who you are. Passwords, keys and multi-factor prompts all do that job.
- **Authorization** decides what you may do ((roles, policies))
  say: Authorization decides what you may do once you are in. That is the job of roles and policies.
- ==Least privilege== → grant only what the task needs
  say: Least privilege means you grant only what the task needs, and nothing more.
- **Short-lived credentials** beat long-lived keys
  say: Short-lived credentials beat long-lived keys, because a stolen one stops working soon.
! One shared admin account for the whole team
  say: The trap to avoid is one shared admin account for the whole team.

## [Data] Data protection

### Protect the data itself
say: Data protection. Protect the data itself.
- **Encrypt in transit** → TLS between every service
  say: Encrypt data in transit, with T L S between every service.
- **Encrypt at rest** → and control who can use the keys
  say: Encrypt data at rest, and control who can use the keys.
- ==Public by default is the classic leak== → block public access at the account level
  say: Storage that is public by default is the classic leak. Block public access at the account level.
- **Backups** you have never restored are only a hope
  say: Backups you have never restored are only a hope, so test a restore.
! Encryption switched on, keys readable by everyone
  say: The trap is encryption switched on, with keys that everyone can read.

## [Detect] Detection and response

### See it, then act
say: Detection and response. See it, then act.
- **Log every control-plane action** → who did what, when, from where
  say: Log every control-plane action, so you know who did what, when, and from where.
- **Alert on the few events that matter** ((root logins, policy changes, public exposure))
  say: Alert on the few events that matter, like root logins, policy changes and public exposure.
- ==Shared responsibility== → the provider secures the cloud, you secure what you put in it
  say: Remember shared responsibility. The provider secures the cloud, and you secure what you put in it.
- **Practice the response** → a runbook you have run once beats one you have only read
  say: Practice the response. A runbook you have run once beats one you have only read.
! Logs that nobody reads
  say: The trap is logs that nobody reads.
