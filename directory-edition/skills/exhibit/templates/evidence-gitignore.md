# The .gitignore for the evidence folder

When `.evidence/.gitignore` doesn't exist, create it with exactly these lines, so Git shares none of the private working notes:

```text
# Created by Exhibit. These are private working notes, so Git shares none of them.
# To share the task folders as well, delete the next two lines.
/*
!/.gitignore

# Raw logs are never shared, because they can contain anything.
/.ledger/
```
