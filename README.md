# BAMI

## Taiwan CPU development

Run `bami-cpu` on the Mac. The launcher checks both GitHub accounts, starts
one private CPU VM, clones `manual/normalize-atlas`, and opens an SSH shell.
Google Cloud deletes the VM and boot disk after four hours. Push code to Git
and publish artifacts through VIPER before then. Use `cloud-job` for work that
needs to survive disconnects when the terminal is installed.

### Connect ChatGPT once

Create a dedicated **BAMI CPU** tunnel in [OpenAI Platform](https://platform.openai.com/settings/organization/tunnels)
and associate it with the ChatGPT workspace. Use a separate restricted runtime
key with **Tunnels Read + Use**. In the [BAMI secret](https://console.cloud.google.com/security/secret-manager/secret/bami-cpu-tunnel/versions?project=jep-casanare-03)
in Google Secret Manager, add one version with the tunnel ID on line one and
the key on line two. Keep both out of Git and chat. The first VM checks once
a minute while it waits for that version.

With the VM running, add a custom MCP server in ChatGPT, choose **Tunnel**,
and select **BAMI CPU**. Check `hostname` against the launcher output.
Future launches reuse this registration. Use `bami-cpu --ssh-only` to skip it.

Taiwan retrieves the credential using its attached service account. Any
workload sharing that identity can read this secret. The VM stores a private
copy for its systemd service and connects outbound to OpenAI. The Mac can go
offline once setup finishes. Use one VM per tunnel. To retire access, revoke
the runtime key on Platform and disable its secret version.

### Git access

- In an SSH session with forwarding, use `git` for pvd232 or `agent-github git`
  for pvd2112. Account keys stay on the Mac.
- Without forwarding, Git uses a write-enabled deploy key restricted to
  `pvd232/bami`. Direct ChatGPT commits use pvd2112 as author and committer.
  Anyone running commands as the VM user can use this repository access.
- The VM generates the key in memory-backed storage, loads it into a timed
  SSH agent and deletes the private file. The agent expires by the VM deadline.
  GitHub deploy keys have no built-in expiration. The next launch deletes
  expired registrations created by this launcher. To revoke access sooner,
  use the exact `gh api --method DELETE` command printed during setup.
- The Mac uses `gh` as pvd232 to manage deploy keys. The VM needs only Git and
  SSH for repository operations. Google Cloud storage uses its attached
  service account.
