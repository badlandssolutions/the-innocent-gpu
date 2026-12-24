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

All six snapshots put all 192 memory banks in the top two spare-row availability categories. **188 banks (97.92%) reported Max and four reported High.** The denominator is the number of banks in the histogram. Each square in the chart represents one bank, grouped by category. The driver reports four remapped rows in the uncorrectable-error category, with no pending remap or failure flag. The histogram does not identify which individual banks contain those remaps.

ECC mode is disabled both now and for the next boot. The volatile and aggregate DRAM error fields are N/A. No error frequency or stability verdict can be inferred. The four remapped rows cannot be converted into a lifetime count of error events. Recovery action None means the driver currently requests no recovery action. A maintenance decision belongs to the operator.

The owner runs this RTX 4090 around the clock. [NVIDIA launched the model in October 2022](https://blogs.nvidia.com/blog/in-the-nvidia-studio-october-12/). The six samples cover 118.562 seconds on December 23, 2026. They give the operator a baseline to compare with the next alert. The training interruption was simulated separately.

## References

[NVIDIA-SMI](https://docs.nvidia.com/deploy/nvidia-smi/) · [Row remapping](https://docs.nvidia.com/deploy/a100-gpu-mem-error-mgmt/latest/row-remapping.html) · [Histogram definitions](https://docs.nvidia.com/deploy/a100-gpu-mem-error-mgmt/latest/user-visible-statistics.html) · [PCI identifiers](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/identifiers-for-pci-devices)
