# Problem statement

A platform or security engineer can change which MCP operations an agent may use,
then discover after rollout that a legitimate workflow can no longer update a file,
reply to a message, or leave a comment. A clean process exit and an apparently
confident response can conceal the lost state change.

MCP PolicyCheck runs the same fixture workflow against a known-good policy and its
candidate. It identifies the affected workflows, retains redacted observations,
and gives CI a deterministic gate. Policy authors can inspect the required
business outcome, tool decisions, fixture effects and any extra confirmations
before choosing to deploy.
