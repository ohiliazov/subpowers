# Garmin credential support

A host can pass a key into a reader process without saving it. A saved environment variable can also be readable by every command in the session. Neither behavior establishes secret isolation.

| Host | What works |
| --- | --- |
| Codex CLI and Claude Code on Mac | A trusted launcher can supply GARMIN_PERSONAL_API_KEY on each launch. A local skill can instead read a saved Mac Keychain entry. Neither CLI automatically retained the injected variable in the fresh-profile tests below. |
| ChatGPT desktop with local Codex | The local reader can use the variable if the host passes it, or use Keychain with permission. The desktop app itself was not tested. |
| Ordinary ChatGPT and Claude chats on iPhone or Mac | No documented private, persistent environment binding for an uploaded standalone skill was found. Do not ask for a key or offer a cloud settings file. |
| Current Codex Cloud, including mobile | Personal vault network secrets supply placeholders during tasks. Use the instructions below. Only legacy setup secrets disappear before task execution. |
| Claude Code Cloud, including mobile access | Ordinary variables persist but are readable by environment users. Protected network secrets are attached by host outside the session. They are not environment variables. Garmin needs ApiKey for the token exchange and Bearer for subsequent reads on the same host. No supported way to limit that injection to just the token route was verified. |

On macOS, Codex CLI 0.178.0 and Claude Code 2.1.358 were run in isolated profiles against a local protocol fixture. Each invoked the packaged reader in two new sessions with a synthetic variable and one without. Both received the supplied value twice and reported absence on the third launch. This tests inheritance, not encrypted storage. No iPhone, production account or real health records were used. A specific installation may filter inherited variables.

[Codex shell policy](https://developers.openai.com/codex/config-advanced/) · [Codex Cloud](https://learn.chatgpt.com/docs/environments/cloud-environments) · [ChatGPT skills](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) · [Claude skills](https://support.claude.com/en/articles/12512176-what-are-skills) · [Claude Code cloud environments](https://code.claude.com/docs/en/cloud-environments) · [Claude Code sensitive plugin options](https://code.claude.com/docs/en/plugins/manifest-reference) · [Garmin authentication](https://developer.garmin.com/gc-developer-program/personal/personal-faq/)

## Codex Cloud network secret setup

Use the [current cloud environment guide](https://learn.chatgpt.com/docs/environments/cloud-environments). This is a cloud service. OpenAI stores the key and can substitute it on the network. The task receives the Garmin bearer token and can read the authorized data. Only proceed for users who choose this trust model. Never ask for a secret in chat.

1. On web or desktop open Settings → Codex Cloud → Environments. Create or edit a dedicated environment, keep Who can use set to Only me, and ensure the standalone skill is available there.
2. In the environment configuration use Manage next to HTTP secrets. Request a personal network secret named GARMIN_PERSONAL_API_KEY. Allow only personal.connectapi.garmin.com for that secret. Keep restricted network access and allow that exact destination. Do not configure a direct variable with the same name.
3. Under Settings → Codex Cloud → Personal vault → Add, choose Network secret. Use the same key name and enter the raw Garmin key only in Value. Scope it to the selected environment. Save and publish or republish the environment. If the task prompts for a personal secret, use the private form.
4. Start a new Codex task with that environment on web, desktop or mobile. Run verify --env-only, then repeat in a fresh task to test reuse. Never display the value or placeholder. The reader sends the injected value unchanged in the ApiKey authorization header to Garmin over HTTPS. On success subsequent requests use a separate bearer token. Stop on failure. Never downgrade to a direct variable or expose tokens.

Network substitution is documented by OpenAI. Garmin authentication through the live cloud proxy has not been verified. This is separate from ordinary ChatGPT chats and legacy Codex Cloud.
