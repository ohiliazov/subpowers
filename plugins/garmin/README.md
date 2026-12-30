# Connect Garmin

Ask about your latest ride, last night’s sleep or your weekly training. This independent skill reads your own Garmin Connect data directly from Garmin.

## Codex Cloud on iPhone or Mac

[Set up a personal network secret](skills/garmin/references/hosts.md#codex-cloud-network-secret-setup) in a private environment on web or desktop. Then select that environment in Codex on your phone. OpenAI stores the credential and the task can access Garmin data. This route has not been tested end to end with Garmin.

## Install on your Mac

[Download the Garmin skill](https://raw.githubusercontent.com/ohiliazov/subpowers/main/plugins/garmin/garmin.zip) · [Review the skill](skills/garmin/SKILL.md)

In **Codex**, **ChatGPT desktop with local Codex**, or **Claude Code**, open a local conversation on your Mac. Attach the downloaded ZIP and ask the assistant to install the skill for your account. If you prefer, skip the download and paste this request instead.

> Install the Garmin skill from garmin@subpowers in ohiliazov/subpowers for my account. Verify that it’s enabled, then help me connect Garmin privately.

Approve the installation if prompted. Choose **Set up** if offered or open a fresh local conversation and say **“Connect Garmin.”**

## Already configured a key?

Ask **“Verify Garmin using only the agent environment.”** This checks whether the current session can sign in with GARMIN_PERSONAL_API_KEY without reading health data or using Keychain. Try the same question in a new conversation to test access there. Never paste the value into chat. A shared environment lets other commands read it.

The skill cannot save a variable in its parent app. On Mac, use the private connection below for persistence when your agent does not supply the key. [Which hosts support this?](skills/garmin/references/hosts.md)

## Connect once

1. [Create a Garmin personal key](https://developer.garmin.com/gc-developer-program/personal/personal-api/). **Never paste the key into chat.**
2. Enter it in the separate **Connect Garmin** window. The skill checks it with Garmin before saving it in Mac Keychain.
3. Wait for the assistant to verify the saved connection. Approve a Keychain read only when you just requested it. Then ask **“How far did I cycle last week?”**

Future chats on the same Mac can use that Keychain entry. Ask **“Reconnect Garmin”** to replace an expired key or **“Disconnect Garmin”** to remove the saved entry. Revoke the key in Garmin Connect to disable all copies.

## Availability and privacy

Local reads require a Mac session with permission to run Python 3.10 or later and access Garmin. Saving a new connection also requires a private window and Keychain access. The assistant installs the Keychain library in an isolated environment during setup. Ordinary mobile chats cannot access Mac Keychain. Do not upload a key or paste it into a conversation.

The key goes to Garmin to obtain an access token. The reader keeps the token in memory. Programs authorized to read the Keychain entry can access the key. Your assistant receives the requested results, which may be processed by a remote model. A preconfigured GARMIN_PERSONAL_API_KEY takes precedence over Keychain.

[Command reference](skills/garmin/references/commands.md)
