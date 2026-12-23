---
title: Kingfisher extract
---
# kingfisher extract

# DESCRIPTION

Extract .sra format files into FASTQ or FASTA format, compressed or
uncompressed.

# OPTIONS

# EXTRACTION OPTIONS

**\--sra** *SRA*

  Extract this SRA file [required]

**\--output-directory** *OUTPUT_DIRECTORY*

  Output directory to write to [default: current working directory]

**-f**, **\--output-format-possibilities** {sra,fastq,fastq.gz,fasta,fasta.gz} [{sra,fastq,fastq.gz,fasta,fasta.gz} \...]

  Allowable output formats. If more than one is specified, downloaded
    data will be processed as little as possible [default: \"fastq
    fastq.gz\"]

**\--force**

  Re-download / extract files even if they already exist [default: Do
    not].

**\--spot-sorted**

  Extract reads in spot (submission) order using fasterq-dump, rather
    than the default storage order. Slower, but matches the read order
    of classic fasterq-dump output [default: storage order].

**\--include-technical**

  Preserve technical reads, including sample indexes and barcodes,
    using fasterq-dump \--include-technical \--split-files. This
    requires SRA extraction: use prefetch, aws-http, aws-cp, or gcp-cp
    with get, or a local .sra file with extract. ENA methods, SRA
    output, and \--stdout are incompatible. Reads omitted from the
    deposited archive cannot be recovered. As for other options,
    existing output files are reused based on their names alone, so use
    \--force to replace an earlier extraction made without this option
    [default: exclude technical reads].

**\--read-layout** {sra,10x-atac,10x-atac-bcl,10x-gex,10x-spatial,10x-vdj,illumina-pe,illumina-pe-dual-index,illumina-pe-single-index,illumina-se,illumina-se-dual-index,illumina-se-single-index,parse-wt-dual-index,parse-wt-single-index,custom}

  Assign filenames to extracted streams in SRA read order; this does
    not infer read roles or alter sequences. The default, sra, retains
    numbered names. Other layouts require SRA extraction via prefetch,
    aws-http, aws-cp, or gcp-cp, or a local .sra file; ENA methods, SRA
    output, and \--stdout are incompatible. Index-containing and
    flexible 10x layouts also require \--include-technical. The stream
    count must match the selected layout. See the documentation for
    stream mappings [default: sra].

**\--read-names** *READ_NAMES*

  Provide one unique name per extracted stream, in SRA read order,
    when using \--read-layout custom; for example, R1,I1,I2,R2. Use
    letters, numbers, periods, underscores, or hyphens; begin each name
    with a letter or number and do not use consecutive periods. Names
    cannot be purely numeric. These names require SRA extraction and
    cannot be used with other layouts. Existing custom-layout output is
    never reused, since the stream order it was written with cannot be
    verified; remove it or use \--force.

**\--read-name-style** {simple,illumina}

  Choose the filename pattern for a non-default \--read-layout: simple
    writes \<sample\>\_\<read\>.\<extension\>, while illumina writes
    \<sample\>\_S1\_\<read\>\_001.\<extension\>. No lane number is added
    [default: simple].

**\--sample-name** *SAMPLE_NAME*

  Replace the run accession in filenames for a non-default
    \--read-layout. Use letters, numbers, periods, underscores, or
    hyphens; begin with a letter or number and do not use consecutive
    periods. Can only be used when getting a single run [default: run
    accession].

**\--unsorted**

  Deprecated and has no effect: extraction is now in storage order by
    default. Use \--spot-sorted to instead order reads by spot.

**\--stdout**

  Output sequences to STDOUT [default: Do not].

**-t**, **\--threads** *THREADS*

  Number of threads to use for extraction [default: 8]

# OTHER GENERAL OPTIONS

**\--debug**

  output debug information

**\--version**

  output version information and quit

**\--quiet**

  only output errors

**\--full-help**

  print longer help message

**\--full-help-roff**

  print longer help message in ROFF (manpage) format

# AUTHOR

> Ben J. Woodcroft, Centre for Microbiome Research, School of Biomedical Sciences, Faculty of Health, Queensland University of Technology <benjwoodcroft near gmail.com>

# EXAMPLES

Extract an SRA file to FASTQ.GZ format using 16 threads (default is 8)

  **\$ kingfisher extract \--sra ERR1739691.sra -t 16 -f fastq.gz**
