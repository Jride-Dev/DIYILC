# Troubleshooting and FAQ

[Documentation](../README.md) · [Beta testing](../BETA_TESTING.md)

**Which download is the installer?** Use [v0.9.0-beta.1](https://github.com/Jride-Dev/DIYILC/releases/tag/v0.9.0-beta.1) and its setup EXE/checksum. A source ZIP is not an installer. Check [publication status](../developers/publication.md).

**Unknown publisher?** This beta is unsigned. Verify the official SHA256 and follow your administrator's software policy. A checksum is not a trusted signature.

**Blank or slow 3D?** Try View > Fit project or Reset 3D camera. Check graphics drivers and report GPU/Windows versions. Preserve the project before testing changes. Broad GPU compatibility is not established.

**Recognition misses wires or symbols?** It is experimental. Review overlays and use manual Component/Pin/Trace/Junction tools. Keep uncertain crossings unresolved. Missing OCR does not prevent manual tracing.

**Realistic appearance but unknown pins?** Appearance does not identify a physical package. Inspect evidence and explicitly map the actual variant. Do not guess transistor, tube or pickup pinouts.

**Where are my files?** Projects remain in your chosen folder. Settings: APPDATA\DIYILC. Logs: LOCALAPPDATA\DIYILC\logs; Help > Open log folder opens them. Back up projects before upgrades.

**How do I report a bug?** Help > About DIYILC shows the version. Help > Report a problem and Export diagnostics create local packages. Review/redact private paths and customer data before sharing through [Issues](https://github.com/Jride-Dev/DIYILC/issues/new/choose). Project files are optional. See [security reporting](../../SECURITY.md) for vulnerabilities.
