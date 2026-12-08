# Changelog

## 1.0.0 (2026-10-27)

- Initial contribution to aws/tools-for-devops-agent: SPEKE / DRM Reference for AWS Elemental Media Services.
- Covers SPEKE v1 and v2, CPIX authoring, multi-key presets and the key rotation versus multi-key trade-off, DRM system IDs, commonEncryptionScheme selection, player CENC/CBCS compatibility, provider selection and a layer by layer DRM troubleshooting runbook.
- Knowledge-only; the optional diagnostics in the troubleshooting runbook use read-only permissions granted separately (EnableMediaSpekeDrmDiagnostics in the shared IAM template, default off).
- Shaped to the AWS Ops Agent (formerly AWS DevOps Agent) skill-eval best practices: reference links carry load conditions, the DRM system ID, trade-off and SPEKE v1 vs v2 tables moved to references/lookup-tables.md, and a self-check runs before answering.
- Maintainer review: the optional diagnostics add-on parameter (EnableMediaSpekeDrmDiagnostics) removed from the shared IAM template, since apigateway:GET on REST APIs and the ACM certificate reads are in AIDevOpsAgentAccessPolicy v16; README prerequisites updated.
- SME technical review of the full set: key rotation is described per MediaPackage version. MediaPackage v1 with SPEKE v2 returns `UnprocessableEntityException` for a nonzero rotation interval, and MediaPackage v2 rotates keys on live TS and CMAF endpoints with SPEKE v2 (`Encryption.KeyRotationIntervalSeconds`, 300 s minimum; `SpekeVersion` `V2_0` or `V2_1`, and `ContentKeyPeriodConfiguration` for start and end time signaling). The architecture step, trade-off, self-check, lookup table, EMPv1 versus EMPv2 table, troubleshooting row and the `spk-rotation-limit` eval case follow. `PRESET-VIDEO-8` is four keys (SD+HD1, HD2, UHD1, UHD2) per the API, presets 6 and 7 are added to the table, the v2 spelling `PRESET_VIDEO_n` is noted, and the EMPv2 row for MSS and HLS-TS output now reads Yes.
