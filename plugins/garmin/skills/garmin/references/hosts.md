# Garmin credential support

A host can pass a key into a reader process without saving it. A saved environment variable can also be readable by every command in the session. Neither behavior establishes secret isolation.

| Host | What works |
| --- | --- |
| Codex CLI and Claude Code on Mac | A trusted launcher can supply GARMIN_PERSONAL_API_KEY on each launch. A local skill can instead read a saved Mac Keychain entry. Neither CLI automatically retained the injected variable in the fresh-profile tests below. |
| ChatGPT desktop with local Codex | The local reader can use the variable if the host passes it, or use Keychain with permission. The desktop app itself was not tested. |
| Ordinary ChatGPT and Claude chats on iPhone or Mac | No documented private, persistent environment binding for an uploaded standalone skill was found. Do not ask for a key or offer a cloud settings file. |
| Codex Cloud, including mobile access | Protected secrets are removed before agent commands execute. Ordinary variables are visible to commands. |
| Claude Code Cloud, including mobile access | Ordinary variables persist but are readable by environment users. Protected network secrets are attached by host outside the session. They are not environment variables. Garmin needs ApiKey for the token exchange and Bearer for subsequent reads on the same host. No supported way to limit that injection to just the token route was verified. |

On macOS, Codex CLI 0.178.0 and Claude Code 2.1.358 were run in isolated profiles against a local protocol fixture. Each invoked the packaged reader in two new sessions with a synthetic variable and one without. Both received the supplied value twice and reported absence on the third launch. This tests inheritance, not encrypted storage. No iPhone, production account or real health records were used. A specific installation may filter inherited variables.

[Codex shell policy](https://developers.openai.com/codex/config-advanced/) · [Codex Cloud](https://developers.openai.com/codex/cloud/environments/) · [ChatGPT skills](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) · [Claude skills](https://support.claude.com/en/articles/12512176-what-are-skills) · [Claude Code cloud environments](https://code.claude.com/docs/en/cloud-environments) · [Claude Code sensitive plugin options](https://code.claude.com/docs/en/plugins/manifest-reference) · [Garmin authentication](https://developer.garmin.com/gc-developer-program/personal/personal-faq/)
