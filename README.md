# One shell, one countdown

Create a Codespace on this repository. Do not type a command.

When it is up, open `server.log` inside the Codespace. Copy the `LINK OPEN` line into a browser.

That page is the shell. There is no username, no password, no IP, and no port to type. The link is the door. Anyone who opens it can type.

The clock on the page is the life of this computer. It is 150 minutes, from `LIFE_MINUTES` in `.env`, counted from the moment the shell starts. When it reaches zero, the shell stops. Nothing is carried to another computer.

Set the GitHub Codespaces idle timeout to 150 minutes as well. If GitHub's timer is shorter, GitHub stops the computer first. Typing in the shell does not reset either clock.

This repository does not use Redis, a PAT, QStash, or a Cloudflare worker.
