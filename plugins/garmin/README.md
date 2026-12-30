# Garmin for ChatGPT, Claude and Codex

**Want to compare your runs or rides?** Choose your app below. You don't need a developer account or a code editor.

## ChatGPT and Claude

[Download Garmin Activities](https://raw.githubusercontent.com/ohiliazov/subpowers/main/plugins/garmin/garmin-activities.zip) · [Read what it does](chat/garmin-activities/SKILL.md)

Save the ZIP without opening it. This version analyzes files you choose. It never needs a Garmin key and cannot sync your account.

- **ChatGPT** — Open **Plugins → Skills → Add → Upload from your computer**. Select the ZIP. Review the skill and install it if prompted. [ChatGPT help](https://help.openai.com/en/articles/20001066-skills-in-chatgpt)
- **Claude** — Open [Plugins](https://claude.ai/plugins) → **Add → Upload plugin** and choose the ZIP. If your sidebar shows Customize, open **Customize → Skills → + → Create skill → Upload a skill**. [Claude help](https://support.claude.com/en/articles/12512180-use-skills-in-claude)

If the upload option is missing, your account or organization may not allow custom skills. You can still attach the activity CSV directly to a chat that supports file analysis.

**Try it first** — Ask “Show me the Garmin Activities demo with fictional runs.”

**Use your own activities** — In [Garmin Connect](https://connect.garmin.com/) on the web, open **Activities → All Activities**. Scroll until the dates you want are loaded, then choose **Export CSV**. [Garmin export help](https://support.garmin.com/en-US/?faq=W1TvTPW8JZ6LfJSfK512Q8)

Remove private columns you don't need, such as locations or activity titles. Attach the CSV to your chat and ask “Compare my last two complete weeks of running.” Your chat service receives the file. Never upload a key or password.

## Codex and Claude Code

For a live connection, open the local app on your computer. Copy the sentence for your app into a new conversation and approve the installation if prompted. These instructions ask the agent to do the installation for you.

**Codex**

> Install Garmin in my actual Codex user profile. Check the subpowers marketplace first. Use the existing ohiliazov/subpowers source or its verified local checkout if it already lists Garmin. If absent, register it with `codex plugin marketplace add ohiliazov/subpowers`. Only refresh a registered Git source if Garmin is missing. Run `codex plugin add garmin@subpowers` if needed. If the sandbox blocks network access or writing the user plugin cache, request permission for the specific blocked command and retry it. Keep security settings intact. Verify Garmin is installed and enabled and tell me how to open a new chat. Never ask for a key in chat.

**Claude Code**

> Install Garmin in my actual Claude user profile. Check the subpowers marketplace first. Use the existing ohiliazov/subpowers source or its verified local checkout if it already lists Garmin. If absent, register it with `claude plugin marketplace add ohiliazov/subpowers`. Only refresh a registered Git source if Garmin is missing. Run `claude plugin install garmin@subpowers` if needed. If the sandbox blocks network access or writing the user plugin cache, request permission for the specific blocked command and retry it. Keep security settings intact. Verify Garmin is installed and enabled and tell me how to open a new chat. Never ask for a key in chat.

If the app cannot request permission, open the manual installation section below and run the commands in your own terminal. Leave the app’s security settings enabled.

Open a new chat and ask **“Help me connect Garmin privately and check whether my data is available.”** The local version needs Python 3.10+ and a Garmin Personal API key. The agent can locate the installed files for you. See [first use](#first-use).

<details>
<summary>Manual installation for command-line users</summary>

### Codex

```sh
codex plugin marketplace add ohiliazov/subpowers
codex plugin add garmin@subpowers
```

If already registered, skip the first command. Only run `codex plugin marketplace upgrade subpowers` if Garmin is missing from the Git marketplace.

### Claude Code

```sh
claude plugin marketplace add ohiliazov/subpowers
claude plugin install garmin@subpowers
```

If already registered, skip the first command. Only run `claude plugin marketplace update subpowers` if Garmin is missing from the Git marketplace.

</details>

## First use

Open a new local agent session and ask **“Use the Garmin skill to help me connect Garmin and check data availability without showing measurements.”** In Claude Code you can also invoke `/garmin:garmin`.

1. Create your personal key using [Garmin’s instructions](https://developer.garmin.com/gc-developer-program/personal/personal-api/). Never paste it into chat.
2. On a Mac, ask for **Connect Garmin using Mac Keychain** for access across chats. Run the provided command yourself in Terminal and enter the key at the hidden password prompt. Return to chat and ask for a Garmin check. Approve access only when you just requested a read. Choose **Allow** for that request. To disconnect, delete **Subpowers Garmin** in Keychain Access. An existing environment key takes priority.
3. For other setups, prefer a private secret field scoped to the reader as `GARMIN_PERSONAL_API_KEY` when available. Otherwise the skill gives you a complete command for your own Bash or Zsh terminal. Paste the command, then enter the key at the hidden prompt. It uses the installed plugin and forgets the key when the check exits.
4. Check the counts for daily summaries, sleep, HRV and activities over the last seven completed days. Empty results can mean missing records or a pending device sync. A successful check alone does not grant future agent access.

For continued use, ask the skill for session setup. Run its generated command in a private terminal and launch your trusted local agent there. Any process inheriting that environment can read the key. Existing apps cannot inherit a later change. If the host filters the key, use private terminal reads. After closing the agent run `unset GARMIN_PERSONAL_API_KEY`.

The reader requires local Python 3.10+ and HTTPS access. Phones need a compatible runtime or trusted computer. The key goes to Garmin for token exchange. The built-in reader keeps tokens in memory. Agent results can reach a remote model. Saved FIT files may contain precise locations.

## Examples

- “Check whether my Garmin data is available without showing measurements.”
- “Compare my running distance and duration over the last two 28-day periods.”
- “How does last night's sleep compare with my previous 90 days?”

See [skill instructions](skills/garmin/SKILL.md) and [command reference](skills/garmin/references/commands.md) for report semantics, limits and optional SDK use.
