# Changelog

## 0.6.2

- Connected-app tools with capital letters in their names (`connectors__gmail__SEND_EMAIL`) now get a card, and your `deny` and `locks` rules match them.
- Tools that send a draft or reply to a thread (`SEND_DRAFT`, `REPLY_TO_THREAD`) get a card.
- Long runs of blanks in a reply, or of options in a terminal command, no longer stall the plugin. Neither does a long command that repeats words such as `find` or `git`. The same fix is in the Claude Code plugin (now 0.1.1).
- A terminal command over 50,000 characters is not parsed. It gets a card that says so.
- README: a Known limits section. It now says that a card nobody answers means Hermes does not run the call, and that the Desktop canvas is drawn over the app, not behind the chat.
- Added `SECURITY.md` and CI on Linux and macOS.

## 0.6.1

- The guidance block is added once per chat instead of on every turn. It comes back after a compression drops it, or when a chat moves to Desktop. Hermes replays it from the history otherwise, so the marks work the same with fewer tokens.
- A test no longer lets Hermes build a dependency environment inside its temporary home.

Earlier versions: see the commit history.
