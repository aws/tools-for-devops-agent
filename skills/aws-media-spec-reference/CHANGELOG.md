# Changelog

## 1.0.0 (2026-10-27)

- Initial contribution to aws/tools-for-devops-agent: Media Spec Reference (AV1, SCTE-35, SCTE-104, MediaPackage v2 response headers).
- Lookup tables for AV1 profiles, tiers and levels, SCTE-35 splice commands with the full segmentation_type_id and UPID tables, SCTE-104 opIDs, request types and result codes, and MediaPackage v2 manifest and segment response headers including CMSD fields.
- Knowledge-only; no AWS API permissions required.
- Shaped to the AWS Ops Agent (formerly AWS DevOps Agent) skill-eval best practices: the description opens with when to use the skill, reference links carry load conditions, and a Gotchas section and a self-check before answering were added. The MediaPackage v2 headers reference now says what x-amzn-mediapackage-active-input means.
- SME technical review of the full set: the PASSTHROUGH, SCTE35_ENHANCED and NONE modes are attributed to MediaPackage HLS ad markers (v1 `AdMarkers`: NONE, SCTE35_ENHANCED, PASSTHROUGH, DATERANGE; v2 `AdMarkerHls`: DATERANGE, SCTE35_ENHANCED), with MediaLive's HLS `AdMarkers` values (ADOBE, ELEMENTAL, ELEMENTAL_SCTE35) stated separately; 0x19 is Program Start - In Progress; the segmentation_type_id table adds 0x00, 0x01 Content Identification, 0x02 Call Ad Server and 0x15 to 0x18; the UPID table adds 0x02, 0x04, 0x05, 0x07, 0x0B, 0x0F, 0x10 and 0x11, so defined values are no longer reported as undefined. The capture source line in references/mediapackage-v2-response-headers.md no longer names a customer, event or Region.
