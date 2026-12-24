# premiers | Getting started

Claudia is an assistant for your computer, focused on code. You talk or write to her; she works in your projects and answers out loud. The reasoning goes through Claude Code, with your own Claude account.

## What you need
Claude Code | Anthropic's program, and a paid Claude plan: the free plan does not include it. Without it, only immediate commands work.
Git | to see the state of your projects.
A microphone | optional: everything also works in writing.

## The setup assistant
On first launch, if something is missing, the assistant opens. To see it again: "open the setup assistant", or Settings, "Health check".
1. Untick what you do not want, then click "Install". The button gives the total size: Claude Code about 330 MB, the voice 63 MB, transcription 465 MB. You can leave the page, the installation goes on.
2. Click "Sign in". A terminal opens with Anthropic's program, then your browser: you sign in directly with Anthropic. Claudia sees neither your password, nor your code, nor your sign-in key; she only asks Claude Code whether it is signed in.
3. Click "Get started".
Claude Code is installed with the official installer, in your personal folder. Git goes through the system, which may ask for your password in its own window. In a terminal, `claudia install` does the same.
You can also ask Claudia in writing: "download what is missing". She waits for your OK before each download.

## First request
1. Pick a project in the list at the top right, or say "switch to project shop".
2. Write or say "run the tests", "explain this project" or "what has changed?".
3. If Claudia asks for permission, answer "yes" or "no", or click.

## Example requests
Code | "fix the failing test", "add a contact page", "review my changes"
Long work | "do it in the background: write the payment module tests"
Screen | "where do I click?", "what is this error?"
Everyday | "remind me in ten minutes to check the oven", "take a note: call Emma", "open the browser"
Herself | "speak faster", "switch to Opus", "how is the task going?", "how do I mute the microphone?"

# dashboard | The dashboard, page by page

`claudia open`, or the Claudia icon in the applications menu, opens Claudia's window; if there is one already, it comes back to the front. F5 reloads, Ctrl and + or − change the text size. External links open in your browser. If the system's web engine is missing (WebKitGTK 4.1 on Linux, WebView2 on Windows), a browser takes over. At the top right, on every page: the active project and the permission mode. When Claudia sees the screen, a "Sees the screen" button also appears: one click stops her.

## Home
The conversation. At the bottom, the message box: Enter sends, Shift+Enter adds a line. You can paste or drop up to four images. The microphone button starts and stops listening; if voice is stopped, it starts it. Permission requests appear here. "Stop" cuts the current answer. On the right: the card Claudia displays, what is running and the next reminders.

## Projects
On the left, your projects, with a filter. On the right, the chosen project: "Work on this" makes it active; "Open editor" and "Open folder"; known commands, run with one click, with live output; the Git state, where clicking a file shows its changes; "Hand over a task".

## Tasks
Background tasks: start one, stop it, resume it, open "Details" for the full instructions and every action taken, even while it works, and "Report" at the end.

## Planner
Notes and reminders: add, tick, delete.

## Activity
Everything Claude read, ran or changed, and what was allowed or refused.

## Extensions
Skills, plugins and MCP servers: add, pause, edit, delete.

## Settings
Permissions, voice, models, screen, projects, memory, look, then "Health check", which says what is ready and what is missing.

## Help
This documentation, with a search. On a small screen, reach it through Settings, "Health check" card.

# voix | Talking and listening

## Four ways to talk
The button | the microphone on the Home page: one click to start, one click to finish.
The key | the one left of 1, held while you talk. Adjustable. On Wayland it only works in front of some windows: prefer a shortcut.
A desktop shortcut | bind a key to the command `claudia talk` in your system settings: one press starts, another finishes.
The word "Claudia" | turn it on in Settings, Voice. The microphone then stays open: say "Claudia, run the tests". Anything not addressed to her is forgotten at once.

## Immediate commands
Understood on the spot, without Claude, so with no delay and no use of your subscription.
Project | "run the tests", "start the server", "stop the server", "switch to project X", "project status", "which project"
Time | "what time is it", "set a timer for 5 minutes", "remind me in 10 minutes to…"
Notes | "take a note: …"
Model | "switch to Opus", "use Sonnet for background tasks", "high effort", "which model are you using"
Permissions | "free mode", "ask mode", "read only mode"
Tasks | "stop the task", if there is only one; "resume the task"
Screen | "keep an eye on the screen", "stop watching the screen", "clear the drawings"
Extensions | "list your skills", "enable the skill X", "pause the plugin X"
Speech | "stop", "repeat", "mute the microphone"
Windows | "open the dashboard", "open the help", "open the setup assistant"
Any other sentence goes to Claude, including the same requests worded differently.

## Interrupting
"Stop" ends the speech and the current answer; background tasks and servers go on. Talking to Claudia while she answers also interrupts her. "Mute the microphone" turns off the word "Claudia". To keep her silent but still answering in writing, turn off "Answer out loud".

## The bubble
A small strip at the bottom of the screen shows that she is listening, thinking, speaking or waiting for permission. Clicks go through it.

## Being better understood
Add names and acronyms in Settings, Voice, "Words to recognise", then restart voice. Your project names are already there. A larger Whisper model understands better, but more slowly.

# projets | Projects and commands

## Finding projects
Claudia searches the usual folders (Documents, Projects, dev, code, src…) down to three levels. A project is a folder with Git, `package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod` or similar. If yours is missing, add its parent folder in Settings, Projects, "Folders to search".

## Active project
Questions are about it, and Claude works in its folder. Its `CLAUDE.md` or `AGENTS.md` is read. Without a project, the conversation is general.

## Commands
Claudia recognises `package.json` scripts, Python, Cargo and Go tests, and `Makefile` targets. To add one: Projects page, "Add or replace a command", or ask her; when asked, she always wants your OK, because that command can then be run without a question. The names `tests`, `construire`, `serveur` and `verifier` are understood when you say "run the tests" or "start the server".

## Output and verdict
Output is shown live. At the end, Claudia gives a verdict: number of tests passed or failed, or the error code. The last 20 commands stay readable in full, and the last 400 lines of older ones. A server started this way stops with Claudia.

# taches | Background tasks

A background task is a separate Claude session, in its own program. It works while the conversation stays free, and keeps going if you close the dashboard, stop Claudia or she restarts.

## Starting
Say "do it in the background: …", or write the instructions on the Tasks or Projects page. Give the goal, the constraints and what proves it is done: the task cannot ask you a question.

## Limits
One task per project, three at a time. A task cannot start another one, change settings, or add an extension. It keeps the model and effort chosen for tasks when it started.

## Following
Ask "how is the task going?": Claudia reads everything it did. On the Tasks page, "Details" shows the full instructions, each action with its time and result, and what it is waiting for. If an action needs permission, the question appears on Home and the task waits ten minutes at most. With Claudia closed, a notification tells you and the task waits for your return; Claudia's own tools (reminders, notes, project commands) are unavailable to it until then.

## End and stop
At the end, Claudia says the result, and the report stays on the page. A stopped task leaves already changed files as they are: review them with Git. If a task ends while Claudia is closed, the result is said at the next start.

`claudia stop` lets tasks work; `claudia stop all` cuts them too. Updating or removing the installed app cuts them.

## Resuming
A task that was stopped, interrupted (PC switched off, update) or failed keeps a "Resume" button on the Tasks page. You can also say "resume the task", and add a detail: "resume task 3, but leave the tests alone". It starts again with its memory, first checks where the files stand, and uses the model and effort set at that moment. If its memory is gone, it starts from the instructions and the list of what it already did. A task never resumes by itself.

For this, Claude Code keeps the sessions of tasks on this PC, in `~/.claude/projects`, like your own sessions.

# agenda | Notes, reminders and memory

Notes | "take a note: …". Claudia can read, change, tick and delete them. They stay until you delete them.
Reminders and timers | "remind me in an hour to…", "remind me tomorrow at 9 to…". Said out loud and displayed, one year ahead at most. If the PC was off or asleep, the reminder is given when it is back, marked as late.
Memory | "remember that I prefer pnpm". Read at every conversation. In Settings, Memory, everything can be read and corrected; "forget that…" works too. Passwords and keys are refused there.

## Finding things again
"What did I ask you yesterday about payments?": Claudia searches the conversation and her actions of the last 60 days.

# permissions | Permissions

## The three modes
Free | she acts right away, but asks before anything irreversible. This is the starting mode.
Ask first | she asks before every change and every command. Plain reads go through.
Read only | she reads and explains, and changes nothing.
Change mode at the top right, in Settings, or by saying "read only mode".

## What counts as irreversible
Deleting, pushing to a remote repository, discarding work in Git, publishing, installing software, acting on GitHub or a server, stopping programs, writing outside the project, reading a secrets file, using an MCP tool that sends, pays, publishes or deletes. This setting is called "Ask before anything irreversible". It is a safety net against a misheard sentence, not absolute protection: a script started by a harmless command can do something else. Keep your projects in Git.

## What always needs your OK
In every mode, as soon as the request goes through Claude: adding or deleting an extension, switching to a more permissive mode, removing the safety net, keeping the microphone open, keeping an eye on the screen, changing the editor, adding a project command, downloading, erasing the conversation, restarting. This way, text read in a file or a page cannot widen her powers.

## What the question says
It states the risk, then what the command is for, according to Claude. The exact command is on screen, never read aloud. If in doubt, the command is what counts.

## Answering
"Yes" or "no", by voice or with a click. No answer after ten minutes means no. After a refusal, Claudia does not try another way.

## What she can never do
Read or change her own private files directly: local key, settings, database. She only adjusts herself through her tools, under the rules above. She points at things on screen but does not click for you.

# extensions | Extensions: skills, plugins, MCP servers

Skill | instructions Claudia follows when the topic calls for it.
Plugin | a bundle of skills, commands and servers.
MCP server | tools on another service: tickets, database, documents…

## Adding a skill or plugin
1. Extensions page, "Skill or plugin".
2. Paste a GitHub link, the path of a folder or of a `.zip` or `.skill` archive, or pick from the catalogue at the bottom.
3. "See what it contains": nothing is downloaded yet.
4. Tick what you want, then "Download and add". The size is on the button.
By voice: "install the plugin…".

## Writing a skill
Extensions page, "Write a skill", or say "create a skill to review my emails".

## Adding an MCP server
Paste its address, its command, a JSON block or the `claude mcp add …` line. If the service needs you to sign in, a "Sign in" button opens its page. A key is typed on the page, never in the conversation: it stays on your PC and is not shown again.

## Server states
connected | its number of tools is shown
sign-in needed | click "Sign in"
value needed | a key is missing
failed | the reason is shown below; often, the program is not installed

## Safety
When added, permissions granted in advance, automatic scripts, programs and settings of a plugin are removed. But a skill remains text that Claude follows, and a local MCP server is a program running with your rights: only add what you trust. Your Claude Code is not modified. A change applies from the next question.

# ecran | Seeing and pointing at the screen

When you talk about what is displayed, a picture of the screen goes with your question. Claudia can then circle, frame, highlight or point an arrow at what you are looking for. Drawings vanish by themselves, or as soon as the page changes.

## Asking
"Where do I click?", "circle the button", "what is this message?", "show me how to turn this on". To erase: "clear the drawings".

## Keeping an eye on the screen
In Settings, Screen. Answers come faster and, on Linux, the last 30 seconds stay in memory: "what just happened?". Otherwise Claudia only looks when you mention it, and stops after three minutes.

## On Linux
The first time, the desktop asks which screen to share. It needs `python3-gi` and `gstreamer1.0-pipewire`, included with Ubuntu. One screen at a time.

## On Windows
The main screen only, without the memory of the last 30 seconds.

# modeles | Models and effort

## Choosing
Settings, Claude. The conversation and background tasks each have their own model and effort level. By voice: "switch to Opus", "high effort".

## Advice
Conversation | Sonnet with low effort: answers arrive in about one second.
Complex work | Opus or Fable, with more effort: slower, and uses more of your subscription.
Background tasks | medium or high effort, since you are not waiting.

## Effort levels
low, medium, high, xhigh (extra high), max. Not every model accepts them all; Claudia then uses the closest one below.

## A model is missing
The list comes from your Claude Code: update it. It is read again every 30 minutes. `CLAUDIA_CLAUDE` forces a specific Claude Code program.

# reglages | All settings

Change them on the Settings page, or by asking Claudia. Here are their exact names, effects and values.

{reglages}

# vieprivee | Privacy

Voice | transcribed and synthesised on your PC. No sound is recorded or sent.
What goes to Anthropic | your written or transcribed questions, the files Claude reads to answer, and the picture of the screen when the question is about it. Everything goes through your Claude Code account.
Extensions | an MCP server receives what Claude sends it.
The dashboard | only listens on your PC (127.0.0.1) and requires a local key.
Logs | they contain nothing of what is said.

## Where the data is
`~/.local/share/claudia` on Linux, `%LOCALAPPDATA%\Claudia` on Windows. Conversation, activity, tasks and commands older than 60 days are erased. Notes, upcoming reminders and memory stay.

## Erasing
"Erase our conversation", or Settings, Memory. To delete everything: stop Claudia with `claudia stop all`, then delete that folder.

# depannage | Troubleshooting

First step: Settings, "Health check", or ask "what is wrong?". Claudia reads her state, her programs and her latest errors.

## She does not answer
Look at "Claude account" in the health check. If it is missing, open the setup assistant and click "Sign in", or run `claude auth login` in a terminal. A message about a limit comes from your subscription: wait, or choose a lighter model.

## She does not hear
1. Check that "Voice service" is running in Settings, Voice.
2. Choose the right microphone in the same place.
3. Check that the transcription model is ready in the health check.
4. If the key does nothing on Wayland, bind `claudia talk` to a desktop shortcut.

## She does not speak
Check "Answer out loud", the voice service, and the voice file in the health check. Without it, a more robotic backup voice takes over.

## A project is missing
Add its parent folder in Settings, Projects.

## She does not see the screen, or does not draw
Share the screen again when the desktop asks. Drawings need the bubble: turn on "On-screen bubble".

## A page shows an error
Reload it with F5. If it continues, say "restart yourself", or run `claudia restart`. Running background tasks keep going.

## Updating
Download the latest version from https://github.com/LyannEpitech/claudia/releases/latest and install it over the current one: settings, notes and conversation stay. Claudia stops during installation. She does not check for new versions herself.
Unstable versions (`0.1.1-unstable.2`, marked "Pre-release" on https://github.com/LyannEpitech/claudia/releases) bring new features earlier, possibly with bugs. The next stable version installs over them.

## Logs
`coeur.log`, `voix.log` and `installation.log`, in the data folder.

# technique | Commands and inner workings

## Terminal commands
`claudia start` | runs the core, the voice and the bubble; add a name (`coeur`, `voix`, `bulle`) for just one
`claudia stop` | stops the app, or just one program; background tasks keep going
`claudia stop all` | also cuts background tasks
`claudia restart` | stops then starts
`claudia status` | what is running
`claudia open` | opens the dashboard; add a page, such as `claudia open taches`
`claudia talk` | starts or finishes listening
`claudia ask "…"` | asks a question and prints the answer
`claudia say "…"` | makes Claudia speak
`claudia install` | downloads what is missing, step by step: `dependances`, `voix`, `whisper`
`claudia doctor` | what is ready, what is missing
`claudia shortcut` | adds Claudia to the applications menu
In French: demarrer, arreter, relancer, etat, ouvrir, parler, demander, dire, installer, diagnostic, raccourci. From the source code on Windows: `.venv\Scripts\python -m claudia …`.

## The programs
The core | connects everything and serves the dashboard on `127.0.0.1`, port 47910
The voice | microphone, Whisper transcription, Piper voice
The bubble | the strip and the drawings on screen
Claude Code | a session kept open, in the active project's folder

## What Claudia does not do
She does not click or type in your windows, does not run on a phone or on macOS, and has no recurring scheduled jobs. Closing the window does not stop her: `claudia stop` does.
