# WS-01 | Evidence notes

One GeForce RTX 4090 in a working Windows system. Times use Central European Time (UTC+01:00) on 23 December 2026. WS-01 is a pseudonym. The real hostname, GPU UUID, serial number, PDI, account details, process list and network details are excluded. The bus address is a local PCI location. No GPU management command, ECC switch, reset or stress test took place.

## Scope of the record

- 01 and 07 contain verbatim stdout from scoped NVIDIA-SMI queries. They cover ECC, retired pages and remapped rows.
- 02 contains selected lines retained byte for byte from the full diagnostic read. Sections that may carry unique identifiers were excluded. It is an excerpt.
- 03 contains selected original XML values reserialized without the external DTD, private identifiers or process information. It is a structured extract.
- 04 and 06 contain direct board inventory and a single passive operating sample.
- 05_sample_01 through 05_sample_05 and 08_later contain separate verbatim CSV queries. The six records are observations of one device over a short interval. They do not represent six independent cards or a long-term reliability study.
- capture.json and capture_later.json list the exact argument vectors, observation times, file sizes and SHA-256 values for the twelve GPU captures. Matching file hashes test copy integrity. They cannot authenticate the original hardware or establish when prior remaps occurred.

## What we can say

The driver reports four active row remappings attributed to uncorrectable errors, no pending remap and no past remapping failure flag. All 192 reported banks fall into Max (188) or High (4). The fraction 188/192 is 97.92% of banks in Max. It does not measure remaining spare rows or expected life. The histogram gives counts only, without physical bank positions. A matching count of four High banks and four remapped rows does not identify which rows belong to which banks.

ECC mode is disabled both now and for the next boot. The volatile and aggregate DRAM error fields are N/A. No error frequency or stability verdict can be inferred. The four remapped rows cannot be converted into a lifetime count of error events. Recovery action None means the driver currently requests no recovery action. A maintenance decision belongs to the operator.

The owner reports longstanding observations. The files cover only the stated short interval. No assumption about historical stability is part of the numeric results. Simulated scenarios are kept outside this directory.

## References

[NVIDIA-SMI](https://docs.nvidia.com/deploy/nvidia-smi/) · [Row remapping](https://docs.nvidia.com/deploy/a100-gpu-mem-error-mgmt/latest/row-remapping.html) · [Histogram definitions](https://docs.nvidia.com/deploy/a100-gpu-mem-error-mgmt/latest/user-visible-statistics.html) · [PCI identifiers](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/identifiers-for-pci-devices)
