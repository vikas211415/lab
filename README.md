# Experiment 8: AWS IAM Operations

Beginner-friendly Cloud Computing Lab exercise for inspecting IAM users/groups, adding three specified users to existing groups, verifying membership, and showing the policies attached to those groups. It uses Python and Boto3 in GitHub Codespaces.

> **Safety:** A normal run is read-only. Membership changes are made only when you explicitly pass `--apply`. The program does not create/delete users or groups and does not create, attach, detach, or edit policies. It adds only the three mappings listed in the lab.

## Files

- `experiment8.py` — main program
- `requirements.txt` — Python dependency
- `README.md` — setup and run instructions

## Prerequisites

1. An AWS account with the lab's existing IAM users (`user-1`, `user-2`, `user-3`) and groups (`S3-Support`, `EC2-Support`, `EC2-Admin`). The program will not create them.
2. AWS credentials available to Boto3 in Codespaces (for example, a configured AWS CLI profile or environment credentials supplied as Codespaces secrets). Never commit credentials or paste secret keys into the Python files.
3. The AWS identity must be allowed to call STS `GetCallerIdentity` and IAM read operations (`ListUsers`, `ListGroups`, `GetGroup`, `ListAttachedGroupPolicies`, `ListGroupPolicies`, `GetGroupPolicy`, `GetPolicy`, and `GetPolicyVersion`). To apply memberships, it additionally needs `iam:AddUserToGroup` for the specified users/groups.

AWS IAM permissions and organizational policies can restrict what the caller can see or change. Use an account/profile provided by your instructor or administrator; do not broaden permissions just to suppress an error.

## Create the files in GitHub Codespaces

Open the repository in a Codespace. In the VS Code Explorer, create `experiment8.py`, `requirements.txt`, and `README.md` at the repository root (the same folder as this README), then paste in the corresponding file contents from this project. Alternatively, if the files are already committed, open the repository root in the Codespaces terminal.

## Run the experiment

### 1. Open a terminal and install dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Configure or verify AWS credentials

If your instructor supplied an AWS CLI profile, configure it in the Codespace terminal (the CLI may need to be installed first):

```bash
aws configure
aws sts get-caller-identity
```

Enter credentials only into the secure CLI prompt; they are stored in your local AWS configuration, not in this project. If using a named profile, verify it with `aws sts get-caller-identity --profile YOUR_PROFILE_NAME`.

If credentials are already provided as environment variables or through another Boto3 credential provider, skip `aws configure`. The script uses Boto3's standard credential chain. You can optionally store credentials as Codespaces secrets and expose them as environment variables; never add them to tracked files. Temporary credentials also require `AWS_SESSION_TOKEN`.

### 3. Inspect IAM (read-only)

```bash
python experiment8.py
```

This verifies the AWS identity and displays users, groups, current membership, and the actual policy statements the script can read. A read-only run does not add memberships.

### 4. Perform the requested group assignments

Review the account and output from the read-only run first. Then run:

```bash
python experiment8.py --apply
```

For a named profile:

```bash
python experiment8.py --profile YOUR_PROFILE_NAME --apply
```

The assignments are:

| User | Group | Expected permission purpose |
|---|---|---|
| `user-1` | `S3-Support` | Read-only access to Amazon S3 |
| `user-2` | `EC2-Support` | Read-only access to Amazon EC2 |
| `user-3` | `EC2-Admin` | View, start, and stop EC2 instances |

The program only adds a user if they are not already a member. It then fetches the group membership again and reports whether it was verified. The permission display is based on the real policies attached to each group; it does not assume the group permissions match the table. To grant those expected permissions, an administrator must have configured appropriate policies on the groups beforehand.

## Understanding the output and errors

- `AWS CONNECTION: SUCCESS` means STS returned the account and caller identity. It does not by itself mean the IAM operations are authorized.
- The policy section lists managed and inline policies and their readable statements (Effect, Action/NotAction, and Resource). Users inherit permissions through their group membership; this script does not change policy documents.
- AWS permissions can also be affected by explicit denies, permissions boundaries, session policies, and organization service control policies. The displayed group policies alone are not a complete evaluation of every effective permission.
- `AccessDenied` / `UnauthorizedOperation`: the output includes AWS's error code and message. Ask the account administrator to grant only the needed permissions or use the correct lab role/profile. An error is never reported as a successful operation.
- Missing credentials: configure an AWS CLI profile or make valid credentials available through the Boto3 credential chain, then retry. Do not put keys in source code.
- Missing users/groups: create or request the lab resources through your instructor/administrator, then rerun. The script will not create them and skips all requested membership changes if any required user/group is missing or cannot be inspected.
- A nonzero process exit code indicates the requested operation did not complete successfully. Read-only inspection returns nonzero if the requested memberships are not yet present, to avoid presenting an incomplete experiment as successful.

## Expected output shape

Exact users, groups, policy names/actions, account details, and AWS request IDs depend on your AWS account. The program prints a lab-record-friendly report with these sections:

```text
========================================
CLOUD COMPUTING LAB
EXPERIMENT 8: AWS IAM OPERATIONS
========================================
AWS CONNECTION: SUCCESS
Account: ...
Caller ARN: ...

IAM USERS:
...

IAM GROUPS:
...

USER GROUP ASSIGNMENT:
...

VERIFYING GROUP MEMBERSHIP:
...

GROUP PERMISSIONS (policies attached to each requested group):
...

PERMISSIONS ASSIGNED THROUGH GROUPS:
...

========================================
RESULT:
IAM OPERATIONS COMPLETED SUCCESSFULLY
========================================
```

The final success line appears only when all three requested memberships are present and the required inspection operations completed without reported errors.
