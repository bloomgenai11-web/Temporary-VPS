# Agent instructions: one Codespace shell

This is one computer. It does not hand off to another computer. There is no username, no password, no IP, and no SSH port. The door is one HTTPS address.

Do not use the other project that rotates machines every 30 minutes. Do not look for Redis, QStash, or a Cloudflare worker.

## Lifetime

The shell lives 150 minutes from the moment it starts. The clock does not reset when you type.

`GET /api/health` returns:

```json
{"ok":true,"leftMs":8900000,"lifeMs":9000000,"machine":"the-codespace-name"}
```

`leftMs` is the time left, in milliseconds. `ok` is false when the computer is stopping.

GitHub also has an idle timeout of 150 minutes. Set it on the account before you create the Codespace, and send `idle_timeout_minutes: 150` in the create call. Typing in this shell does not count as a connection to the Codespace editor, so GitHub's clock keeps running.

## Start

Use a GitHub PAT that can create a Codespace on the repository (`repo` and `codespace`).

1. Read the repository id.

```http
GET https://api.github.com/repos/OWNER/REPO
Authorization: Bearer THE_PAT
Accept: application/vnd.github+json
User-Agent: vps-once
```

Use the numeric `id` from the response.

2. Create one Codespace.

```http
POST https://api.github.com/user/codespaces
Authorization: Bearer THE_PAT
Accept: application/vnd.github+json
User-Agent: vps-once
Content-Type: application/json

{"repository_id":123,"ref":"main","idle_timeout_minutes":150}
```

From the response, keep `name`. Ignore `web_url`. That URL opens the editor, not the shell.

3. Build the shell address.

```text
https://NAME-3001.app.github.dev
```

`NAME` is the `name` field, unchanged. The port is always `3001`.

4. Wait until the shell answers. The machine needs a few minutes to install and start. Repeat this until `ok` is true, or until 10 minutes have passed:

```http
GET https://NAME-3001.app.github.dev/api/health
```

Then the same address, with nothing after it, is the shell page.

## Control

This is not SSH. `ssh`, `scp`, and `localtonet` do not apply. From a sandbox, open a WebSocket:

```text
wss://NAME-3001.app.github.dev/term
```

Rules:

- Send keystrokes as a text frame. A command must end with a newline (`\n`).
- Output comes back as text or binary frames. Treat both as terminal bytes.
- Do not send a JSON object as a command. A frame that starts with `{` is a control frame.
- To set the size, send exactly `{"t":"resize","cols":80,"rows":24}`.
- On connect, the server first sends what is already on screen, then live output.
- The shell is one shared session. `cd` sticks. A later command sees the earlier one. Anyone who has the address shares that same session.
- There is no password on this socket.

A short client, using only Python's standard library, is at `scripts/agent_shell.py`.

```text
python3 scripts/agent_shell.py https://NAME-3001.app.github.dev "uname -a"
```

It waits for `/api/health`, sends the command, and prints the new output.

## Stop early

To stop this computer before the countdown ends:

```http
POST https://NAME-3001.app.github.dev/api/stop
```

No body and no password. The process stops, then it asks GitHub to stop the Codespace.

If that address is already dead, stop it with the same PAT:

```http
POST https://api.github.com/user/codespaces/NAME/stop
Authorization: Bearer THE_PAT
Accept: application/vnd.github+json
User-Agent: vps-once
```

After either call, the shell is gone. Creating another Codespace gives a new `name` and a new address. Nothing from the old shell is kept.

## What you do not have

- No SSH user, no key, no port 22.
- No stable address across computers. The address dies with this Codespace.
- No saved files after the stop. The disk is thrown away.
- Packages you install live only until this countdown ends.
