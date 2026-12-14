# Casco Incident Security Context

Correlate a scoped incident with Casco findings and cloud resource context.

## Prerequisites

An authenticated Casco connector in the Agent Space, access to the intended organization, and the read tools listed in [SKILL.md](https://github.com/aws/tools-for-devops-agent/blob/main/skills/casco-incident-security-context/SKILL.md). Agent types: Chat, incident triage and root-cause analysis. Cloud Security access is needed only for the cloud-specific branch of incident investigation.

## How to Use This Skill

Install this skill from the Casco connector's recommended skills, then ask:

> Use Casco to check whether findings for our checkout application could explain this incident. Separate observed evidence from hypotheses.

The skill limits reads to the selected target, preserves source identifiers and separates source evidence from assumptions. It proposes follow-up actions for the operator; it does not execute changes or testing.

## Validation and maintenance

`evals/evals.json` contains positive, negative and failure-mode scenarios. They are evaluation definitions, not recorded passing results. The repository's standard partner-managed exemptions are in `evals/exemptions.json`. Test the workflow in a non-production Agent Space before production promotion.

Maintained by Casco, with GitHub maintainer renebrandel. For support, contact support+aws-ops-agent@casco.com.

This is sample integration guidance, not intended for production use without additional review and testing.
