#!/usr/bin/env python3
"""Experiment 8: inspect IAM and assign the lab users to existing groups.

This script never creates/deletes IAM resources or changes policies. Membership
changes happen only when invoked with --apply, and only for the three mappings
listed in ASSIGNMENTS.
"""

from __future__ import annotations

import argparse
import sys
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError, ProfileNotFound

ASSIGNMENTS = {
    "user-1": "S3-Support",
    "user-2": "EC2-Support",
    "user-3": "EC2-Admin",
}


def aws_error(operation: str, error: Exception) -> str:
    """Return a useful message without hiding the AWS error response."""
    if isinstance(error, ClientError):
        details = error.response.get("Error", {})
        code = details.get("Code", "Unknown")
        message = details.get("Message", str(error))
        if code in {"AccessDenied", "AccessDeniedException", "UnauthorizedOperation"}:
            return (
                f"{operation} failed: {code}: {message}\n"
                "Check that the configured identity is allowed to perform this IAM operation."
            )
        return f"{operation} failed: {code}: {message}"
    return f"{operation} failed: {error}"


def statements_from_document(document: Any) -> list[dict[str, Any]]:
    if not isinstance(document, dict):
        return []
    statements = document.get("Statement", [])
    if isinstance(statements, dict):
        statements = [statements]
    return [statement for statement in statements if isinstance(statement, dict)]


def show_policy_document(label: str, document: Any) -> None:
    statements = statements_from_document(document)
    if not statements:
        print(f"    {label}: no readable policy statements")
        return
    for statement in statements:
        effect = statement.get("Effect", "(unspecified)")
        action_key = "Action" if "Action" in statement else "NotAction" if "NotAction" in statement else None
        actions = statement.get(action_key, "(no Action/NotAction field)") if action_key else "(no Action/NotAction field)"
        if isinstance(actions, list):
            actions = ", ".join(str(action) for action in actions)
        resource = statement.get("Resource", "(not specified)")
        if isinstance(resource, list):
            resource = ", ".join(str(item) for item in resource)
        print(f"    {label} | Effect: {effect} | {action_key or 'Actions'}: {actions} | Resource: {resource}")


def read_group_permissions(iam: Any, group_name: str) -> tuple[bool, list[str]]:
    """Display attached and inline group policies; return success and policy names."""
    print(f"\n{group_name}:")
    success = True
    policy_names: list[str] = []

    try:
        attached = iam.list_attached_group_policies(GroupName=group_name).get("AttachedPolicies", [])
        if not attached:
            print("  Attached managed policies: none")
        for policy in attached:
            name = policy.get("PolicyName", "(unnamed policy)")
            policy_names.append(name)
            print(f"  Managed policy: {name} ({policy.get('PolicyArn', 'ARN unavailable')})")
            try:
                metadata = iam.get_policy(PolicyArn=policy["PolicyArn"])["Policy"]
                version = iam.get_policy_version(
                    PolicyArn=policy["PolicyArn"],
                    VersionId=metadata["DefaultVersionId"],
                )["PolicyVersion"]
                show_policy_document(name, version.get("Document"))
            except (ClientError, BotoCoreError, KeyError) as error:
                success = False
                print(f"    ERROR: {aws_error(f'Read policy {name}', error)}")
    except (ClientError, BotoCoreError) as error:
        success = False
        print(f"  ERROR: {aws_error('List attached group policies', error)}")

    try:
        inline_names = iam.list_group_policies(GroupName=group_name).get("PolicyNames", [])
        if not inline_names:
            print("  Inline policies: none")
        for name in inline_names:
            policy_names.append(name)
            try:
                document = iam.get_group_policy(GroupName=group_name, PolicyName=name).get("PolicyDocument")
                print(f"  Inline policy: {name}")
                show_policy_document(name, document)
            except (ClientError, BotoCoreError) as error:
                success = False
                print(f"    ERROR: {aws_error(f'Read inline policy {name}', error)}")
    except (ClientError, BotoCoreError) as error:
        success = False
        print(f"  ERROR: {aws_error('List inline group policies', error)}")

    if not policy_names:
        print("  No group policies were found; this group grants no permissions through its own policies.")
    return success, policy_names


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect IAM and assign the Experiment 8 users to existing groups.")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="add missing user/group memberships (without this flag the run is read-only)",
    )
    parser.add_argument("--profile", help="optional AWS CLI profile name; otherwise use the default credential chain")
    parser.add_argument("--region", help="optional AWS region (not required for IAM, but used by the SDK session)")
    args = parser.parse_args()

    print("=" * 40)
    print("CLOUD COMPUTING LAB")
    print("EXPERIMENT 8: AWS IAM OPERATIONS")
    print("=" * 40)
    if not args.apply:
        print("MODE: READ-ONLY (run again with --apply to add the requested memberships)\n")

    try:
        session = boto3.Session(profile_name=args.profile, region_name=args.region)
        sts = session.client("sts")
        iam = session.client("iam")
        identity = sts.get_caller_identity()
    except (NoCredentialsError, ProfileNotFound) as error:
        print("AWS CONNECTION: FAILED")
        print(f"ERROR: {error}")
        print("Configure credentials with an AWS profile, Codespaces secrets, or the AWS credential provider chain.")
        return 1
    except (ClientError, BotoCoreError) as error:
        print("AWS CONNECTION: FAILED")
        print(f"ERROR: {aws_error('Connect to AWS / get caller identity', error)}")
        return 1

    print("AWS CONNECTION: SUCCESS")
    print(f"Account: {identity.get('Account', 'unknown')}")
    print(f"Caller ARN: {identity.get('Arn', 'unknown')}\n")

    success = True
    try:
        users = session.client("iam").get_paginator("list_users").paginate().build_full_result().get("Users", [])
        user_names = sorted(user["UserName"] for user in users)
        print("IAM USERS:")
        print("\n".join(user_names) if user_names else "(none found)")
    except (ClientError, BotoCoreError) as error:
        print("IAM USERS: ERROR")
        print(aws_error("List IAM users", error))
        return 1

    try:
        groups = iam.get_paginator("list_groups").paginate().build_full_result().get("Groups", [])
        group_names = sorted(group["GroupName"] for group in groups)
        print("\nIAM GROUPS:")
        print("\n".join(group_names) if group_names else "(none found)")
    except (ClientError, BotoCoreError) as error:
        print("\nIAM GROUPS: ERROR")
        print(aws_error("List IAM groups", error))
        return 1

    missing_users = sorted(set(ASSIGNMENTS) - set(user_names))
    missing_groups = sorted(set(ASSIGNMENTS.values()) - set(group_names))
    if missing_users:
        success = False
        print("\nERROR: Required IAM users do not exist: " + ", ".join(missing_users))
    if missing_groups:
        success = False
        print("ERROR: Required IAM groups do not exist: " + ", ".join(missing_groups))

    group_members: dict[str, set[str]] = {}
    for group_name in sorted(set(ASSIGNMENTS.values()) & set(group_names)):
        try:
            response = iam.get_group(GroupName=group_name)
            group_members[group_name] = {user["UserName"] for user in response.get("Users", [])}
        except (ClientError, BotoCoreError) as error:
            success = False
            print(f"\nERROR: {aws_error(f'Inspect group {group_name}', error)}")

    # Do not start a batch of membership changes if any requested principal/group
    # is missing or could not be inspected.
    preflight_ok = not missing_users and not missing_groups and len(group_members) == len(set(ASSIGNMENTS.values()))
    print("\nUSER GROUP ASSIGNMENT:")
    if args.apply and preflight_ok:
        for user_name, group_name in ASSIGNMENTS.items():
            if user_name in group_members[group_name]:
                print(f"{user_name} -> {group_name} (already a member; no change needed)")
                continue
            try:
                response = iam.add_user_to_group(UserName=user_name, GroupName=group_name)
                print(f"{user_name} -> {group_name} (added; AWS request ID: {response.get('ResponseMetadata', {}).get('RequestId', 'unavailable')})")
            except (ClientError, BotoCoreError) as error:
                success = False
                print(f"{user_name} -> {group_name} (FAILED: {aws_error('Add user to group', error)})")
    else:
        for user_name, group_name in ASSIGNMENTS.items():
            state = "already a member" if user_name in group_members.get(group_name, set()) else "not assigned"
            print(f"{user_name} -> {group_name} ({state})")
        if args.apply and not preflight_ok:
            success = False
            print("No memberships were changed because the preflight checks failed.")

    print("\nVERIFYING GROUP MEMBERSHIP:")
    for group_name in sorted(set(ASSIGNMENTS.values())):
        if group_name not in group_names:
            print(f"{group_name}: cannot verify (group not found)")
            success = False
            continue
        try:
            response = iam.get_group(GroupName=group_name)
            members = {user["UserName"] for user in response.get("Users", [])}
            group_members[group_name] = members
            expected = [user for user, group in ASSIGNMENTS.items() if group == group_name]
            for user_name in expected:
                verified = user_name in members
                print(f"{user_name} in {group_name}: {'VERIFIED' if verified else 'NOT VERIFIED'}")
                if args.apply and not verified:
                    success = False
        except (ClientError, BotoCoreError) as error:
            success = False
            print(f"{group_name}: verification failed: {aws_error('Verify group membership', error)}")

    print("\nGROUP PERMISSIONS (policies attached to each requested group):")
    policies_by_group: dict[str, list[str]] = {}
    for group_name in sorted(set(ASSIGNMENTS.values())):
        if group_name not in group_names:
            print(f"\n{group_name}: unavailable (group not found)")
            continue
        ok, names = read_group_permissions(iam, group_name)
        policies_by_group[group_name] = names
        success = success and ok

    print("\nPERMISSIONS ASSIGNED THROUGH GROUPS:")
    for user_name, group_name in ASSIGNMENTS.items():
        names = policies_by_group.get(group_name, [])
        if names:
            print(f"{user_name} -> {group_name} -> {', '.join(names)}")
        else:
            print(f"{user_name} -> {group_name} -> no readable policies found")

    # A read-only run is a successful inspection, but cannot claim the requested
    # membership operation completed unless memberships already exist.
    all_memberships_verified = all(
        user in group_members.get(group, set()) for user, group in ASSIGNMENTS.items()
    )
    if not all_memberships_verified:
        success = False

    print("\n" + "=" * 40)
    print("RESULT:")
    if success and all_memberships_verified:
        print("IAM OPERATIONS COMPLETED SUCCESSFULLY")
    elif success and not args.apply:
        print("READ-ONLY CHECK COMPLETED; RUN WITH --apply TO ADD MISSING MEMBERSHIPS")
    else:
        print("EXPERIMENT NOT COMPLETED SUCCESSFULLY — REVIEW THE ERRORS ABOVE")
    print("=" * 40)
    return 0 if success and all_memberships_verified else 1


if __name__ == "__main__":
    sys.exit(main())
