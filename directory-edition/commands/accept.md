---
description: Accept the current work even though Exhibit says it isn't fully proved. Your reason is recorded.
argument-hint: <why you accept it>
disable-model-invocation: true
---
The user typed this command to accept the current work without full proof. Their reason: $ARGUMENTS

If the project has built Exhibit's accept gate, it handles the decision before you see this message. Look for a line from it that starts with "Exhibit recorded".

- **If it's there,** reply in two or three short sentences: what was accepted without proof, where the decision was recorded, and that it lasts until a project file changes.
- **If it isn't,** tell the user that nothing was recorded, because this project hasn't built the accept gate. The build-gates skill can build it if they want.

Don't change any file, run anything or record the decision yourself. Accepting the work doesn't prove it, so don't call it verified, and leave `EVIDENCE.md` and its verdict as they are.
