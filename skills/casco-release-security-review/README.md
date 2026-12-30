# Casco Release Security Review

Review a release's changed surface against existing Casco findings and available security coverage.

## Prerequisites

An authenticated Casco connector in the Agent Space, access to the intended organization, and the read tools listed in [SKILL.md](https://github.com/aws/tools-for-devops-agent/blob/main/skills/casco-release-security-review/SKILL.md). Agent types: Chat, release readiness review and prevention. Cloud Security access is needed only for the cloud-specific branch of incident investigation.

## How to Use This Skill

Install this skill from the Casco connector's recommended skills, then ask:

> Review Casco findings for the checkout API release. The release changes its sign-in endpoint. What concerns and verification gaps should the release owner consider?

The skill limits reads to the selected target, preserves source identifiers and separates source evidence from assumptions. It proposes follow-up actions for the operator; it does not execute changes or testing.

## Validation and maintenance

`evals/evals.json` contains positive, negative and failure-mode scenarios. They are evaluation definitions, not recorded passing results. The repository's standard partner-managed exemptions are in `evals/exemptions.json`. Test the workflow in a non-production Agent Space before production promotion.

Maintained by Casco, with GitHub maintainer renebrandel. For support, contact support+aws-ops-agent@casco.com.

This is sample integration guidance, not intended for production use without additional review and testing.
