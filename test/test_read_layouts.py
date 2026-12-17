import os

import pytest

from kingfisher.exception import KingfisherException
from kingfisher.read_layouts import (
    READ_LAYOUTS,
    apply_read_layout,
    canonical_read_layout,
    parse_custom_read_names,
    read_names_for_layout,
    require_technical_reads_for_sra,
)


@pytest.mark.parametrize('layout,count,expected', [
    ('illumina-se', 1, ('R1',)),
    ('illumina-pe', 2, ('R1', 'R2')),
    ('illumina-se-single-index', 2, ('R1', 'I1')),
    ('illumina-se-dual-index', 3, ('R1', 'I1', 'I2')),
    ('illumina-pe-single-index', 3, ('R1', 'I1', 'R2')),
    ('illumina-pe-dual-index', 4, ('R1', 'I1', 'I2', 'R2')),
    ('10x-atac', 4, ('R1', 'I1', 'I2', 'R2')),
    ('10x-atac-bcl', 4, ('R1', 'I1', 'R2', 'R3')),
])
def test_fixed_layout_registry(layout, count, expected):
    assert read_names_for_layout(layout, count) == expected


def test_parse_aliases_reference_canonical_layouts():
    assert canonical_read_layout('parse-wt-single-index') == 'illumina-pe-single-index'
    assert canonical_read_layout('parse-wt-dual-index') == 'illumina-pe-dual-index'
    assert READ_LAYOUTS[canonical_read_layout('parse-wt-single-index')] is READ_LAYOUTS['illumina-pe-single-index']
    assert READ_LAYOUTS[canonical_read_layout('parse-wt-dual-index')] is READ_LAYOUTS['illumina-pe-dual-index']


@pytest.mark.parametrize('layout', ['10x-gex', '10x-vdj', '10x-spatial'])
@pytest.mark.parametrize('count,expected', [
    (2, ('R1', 'R2')),
    (3, ('R1', 'I1', 'R2')),
    (4, ('R1', 'I1', 'I2', 'R2')),
])
def test_flexible_10x_layouts(layout, count, expected):
    assert read_names_for_layout(layout, count) == expected


def test_custom_layout():
    assert read_names_for_layout('custom', 4, 'R1,BC1,BC2,R2') == (
        'R1', 'BC1', 'BC2', 'R2')


@pytest.mark.parametrize('names', ['R1,I1,R2', 'R1,,R2'])
def test_custom_layout_rejects_wrong_count_or_empty_name(names):
    with pytest.raises(KingfisherException):
        read_names_for_layout('custom', 4, names)


@pytest.mark.parametrize('names', ['R1,../escape,R2', 'R1,bad/name,R2',
                                    'R1,bad\\name,R2', 'R1,R1', '2,1', 'R1,2'])
def test_custom_layout_rejects_unsafe_or_duplicate_names(names):
    with pytest.raises(KingfisherException):
        parse_custom_read_names(names)


def _create_streams(tmp_path, extension='fastq.gz'):
    paths = []
    for number in range(1, 5):
        path = tmp_path / 'RUN_{}.{}'.format(number, extension)
        path.write_bytes('stream {}'.format(number).encode())
        paths.append(str(path))
    return paths


def test_simple_rename_preserves_compressed_contents(tmp_path):
    sources = _create_streams(tmp_path)

    outputs = apply_read_layout(
        sources, 'RUN', 'illumina-pe-dual-index', read_name_style='simple')

    assert [os.path.basename(path) for path in outputs] == [
        'RUN_R1.fastq.gz', 'RUN_I1.fastq.gz',
        'RUN_I2.fastq.gz', 'RUN_R2.fastq.gz']
    assert [open(path, 'rb').read() for path in outputs] == [
        b'stream 1', b'stream 2', b'stream 3', b'stream 4']
    assert not any(os.path.exists(path) for path in sources)


def test_illumina_style_and_sample_name(tmp_path):
    sources = _create_streams(tmp_path, 'fasta')

    outputs = apply_read_layout(
        sources, 'RUN', '10x-atac-bcl', read_name_style='illumina',
        sample_name='patient01')

    assert [os.path.basename(path) for path in outputs] == [
        'patient01_S1_R1_001.fasta', 'patient01_S1_I1_001.fasta',
        'patient01_S1_R2_001.fasta', 'patient01_S1_R3_001.fasta']


def test_layout_count_mismatch_renames_nothing(tmp_path):
    sources = _create_streams(tmp_path)[:2]
    for path in _create_streams(tmp_path)[2:]:
        os.remove(path)

    with pytest.raises(KingfisherException, match='expected 4 read streams but found 2'):
        apply_read_layout(sources, 'RUN', 'illumina-pe-dual-index')

    assert all(os.path.exists(path) for path in sources)


def test_collision_check_happens_before_any_rename(tmp_path):
    sources = _create_streams(tmp_path)
    (tmp_path / 'RUN_I2.fastq.gz').write_bytes(b'existing')

    with pytest.raises(KingfisherException, match='already exist'):
        apply_read_layout(sources, 'RUN', 'illumina-pe-dual-index')

    assert all(os.path.exists(path) for path in sources)
    assert (tmp_path / 'RUN_I2.fastq.gz').read_bytes() == b'existing'


def test_force_replaces_colliding_target(tmp_path):
    sources = _create_streams(tmp_path)
    (tmp_path / 'RUN_I2.fastq.gz').write_bytes(b'existing')

    outputs = apply_read_layout(
        sources, 'RUN', 'illumina-pe-dual-index', force=True)

    assert (tmp_path / 'RUN_I2.fastq.gz').read_bytes() == b'stream 3'
    assert all(os.path.exists(path) for path in outputs)


def test_sra_layout_is_noop(tmp_path):
    sources = _create_streams(tmp_path)
    assert apply_read_layout(sources, 'RUN') == sources
    assert all(os.path.exists(path) for path in sources)


def test_index_layout_requires_technical_reads_for_sra():
    with pytest.raises(KingfisherException, match='--include-technical'):
        require_technical_reads_for_sra('10x-gex', False)
    require_technical_reads_for_sra('illumina-pe', False)


@pytest.mark.parametrize('sample', ['../patient', 'bad/name', 'bad\\name'])
def test_unsafe_sample_name_rejected(tmp_path, sample):
    sources = _create_streams(tmp_path)
    with pytest.raises(KingfisherException, match='Unsafe sample name'):
        apply_read_layout(sources, 'RUN', 'illumina-pe-dual-index', sample_name=sample)
    assert all(os.path.exists(path) for path in sources)


def test_existing_semantic_output_reports_retained_orphan_reads(tmp_path):
    # A paired run with orphan reads leaves RUN.<ext> beside the renamed mates;
    # reusing the existing output must return it just as the extraction did.
    from kingfisher import OutputLocation, _check_for_existing_files
    for name in ('RUN_R1.fastq.gz', 'RUN_R2.fastq.gz', 'RUN.fastq.gz'):
        (tmp_path / name).write_bytes(b'x')
    skip, outputs = _check_for_existing_files(
        OutputLocation(str(tmp_path)), 'RUN', ['fastq.gz'], False, 'illumina-pe')
    assert skip
    assert [os.path.basename(p) for p in outputs] == [
        'RUN_R1.fastq.gz', 'RUN_R2.fastq.gz', 'RUN.fastq.gz']


def test_existing_semantic_output_without_orphans(tmp_path):
    from kingfisher import OutputLocation, _check_for_existing_files
    for name in ('RUN_R1.fastq.gz', 'RUN_R2.fastq.gz'):
        (tmp_path / name).write_bytes(b'x')
    skip, outputs = _check_for_existing_files(
        OutputLocation(str(tmp_path)), 'RUN', ['fastq.gz'], False, 'illumina-pe')
    assert skip
    assert [os.path.basename(p) for p in outputs] == ['RUN_R1.fastq.gz', 'RUN_R2.fastq.gz']


def test_sample_name_rejected_for_multiple_runs(tmp_path):
    # Every run would share the same semantic filenames, so only one would survive.
    import kingfisher
    with pytest.raises(KingfisherException, match='single run'):
        kingfisher.download_and_extract(
            run_identifiers=['SRR0000001', 'SRR0000002'], run_identifiers_file=None,
            download_methods=['prefetch'], output_format_possibilities=['fastq.gz'],
            read_layout='illumina-pe', sample_name='S', output_directory=str(tmp_path))
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize('present,expected', [
    (('R1', 'R2'), ['RUN_R1.fastq', 'RUN_R2.fastq']),
    (('R1', 'I1', 'R2'), ['RUN_R1.fastq', 'RUN_I1.fastq', 'RUN_R2.fastq']),
    (('R1', 'I1', 'I2', 'R2'), ['RUN_R1.fastq', 'RUN_I1.fastq', 'RUN_I2.fastq', 'RUN_R2.fastq']),
])
def test_existing_flexible_layout_output_reused(tmp_path, present, expected):
    from kingfisher import OutputLocation, _check_for_existing_files
    for name in present:
        (tmp_path / 'RUN_{}.fastq'.format(name)).write_bytes(b'x')
    skip, outputs = _check_for_existing_files(
        OutputLocation(str(tmp_path)), 'RUN', ['fastq'], False, '10x-gex')
    assert skip
    assert [os.path.basename(p) for p in outputs] == expected


@pytest.mark.parametrize('present', [('R1', 'I2', 'R2'), ('R1', 'I1', 'I2')])
def test_partial_larger_flexible_layout_output_rejected(tmp_path, present):
    # R1/R2 being complete must not hide a surviving stream from a larger layout.
    from kingfisher import OutputLocation, _check_for_existing_files
    for name in present:
        (tmp_path / 'RUN_{}.fastq'.format(name)).write_bytes(b'x')
    with pytest.raises(KingfisherException, match='Incomplete existing output'):
        _check_for_existing_files(
            OutputLocation(str(tmp_path)), 'RUN', ['fastq'], False, '10x-gex')
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(
        'RUN_{}.fastq'.format(name) for name in present)


def test_force_does_not_overwrite_retained_orphan_file(tmp_path):
    # A local sample_R1.sra yields sample_R1_1/_2 plus orphan sample_R1.fastq;
    # with sample name 'sample', the R1 target is the orphan file itself.
    paths = []
    for name, content in (('sample_R1_1.fastq', b'mate 1'),
                          ('sample_R1_2.fastq', b'mate 2'),
                          ('sample_R1.fastq', b'orphans')):
        (tmp_path / name).write_bytes(content)
        paths.append(str(tmp_path / name))

    with pytest.raises(KingfisherException, match='also an output file'):
        apply_read_layout(paths, 'sample_R1', 'illumina-pe',
                          sample_name='sample', force=True)

    assert [open(p, 'rb').read() for p in paths] == [b'mate 1', b'mate 2', b'orphans']


def test_ena_conversion_ignores_unrelated_numbered_files(tmp_path, monkeypatch):
    # Streams 3/4 from an earlier technical-read extraction must not be
    # converted (and deleted) alongside a fresh two-file ENA download.
    import gzip
    import kingfisher
    from kingfisher.ena import EnaDownloader

    record = b'@r\nACGT\n+\nIIII\n'
    for n in (3, 4):
        with gzip.open(str(tmp_path / 'RUN_{}.fastq.gz'.format(n)), 'wb') as f:
            f.write(record)

    def fake_download(self, run_id, num_threads, output_directory, check_md5sums=False):
        paths = []
        for n in (1, 2):
            path = os.path.join(output_directory, 'RUN_{}.fastq.gz'.format(n))
            with gzip.open(path, 'wb') as f:
                f.write(record)
            paths.append(path)
        return paths

    monkeypatch.setattr(EnaDownloader, 'download_with_curl', fake_download)
    kingfisher.download_and_extract_one_run(
        'RUN', download_methods=['ena-ftp'], output_format_possibilities=['fasta'],
        output_directory=str(tmp_path))

    assert sorted(p.name for p in tmp_path.iterdir()) == [
        'RUN_1.fasta', 'RUN_2.fasta', 'RUN_3.fastq.gz', 'RUN_4.fastq.gz']


@pytest.mark.parametrize('fmt,expected', [
    ('fasta', ['RUN.bam', 'RUN_f1.fasta', 'RUN_r2.fasta']),
    ('fastq', ['RUN.bam', 'RUN_f1.fastq', 'RUN_r2.fastq']),
])
def test_ngdc_conversion_leaves_non_fastq_downloads_alone(tmp_path, monkeypatch, fmt, expected):
    # NGDC listings may include .bam/.sra alongside the FASTQ mates; these
    # must not go through FASTQ conversion (which would truncate them).
    import gzip
    import kingfisher
    from kingfisher.ngdc import NgdcDownloader

    def fake_download(self, run_id, num_threads, output_directory, **kwargs):
        paths = []
        for name in ('RUN_f1.fq.gz', 'RUN_r2.fq.gz'):
            path = os.path.join(output_directory, name)
            with gzip.open(path, 'wb') as f:
                f.write(b'@r\nACGT\n+\nIIII\n')
            paths.append(path)
        bam = os.path.join(output_directory, 'RUN.bam')
        with open(bam, 'wb') as f:
            f.write(b'bam contents')
        return paths + [bam]

    monkeypatch.setattr(NgdcDownloader, 'download_with_ftp', fake_download)
    monkeypatch.setattr(kingfisher, 'gzip_test_files', lambda files: None)
    kingfisher.download_and_extract_one_run(
        'RUN', download_methods=['ngdc-http'], output_format_possibilities=[fmt],
        output_directory=str(tmp_path))

    assert sorted(p.name for p in tmp_path.iterdir()) == expected
    assert (tmp_path / 'RUN.bam').read_bytes() == b'bam contents'


def test_existing_single_stream_output_does_not_report_default_extraction(tmp_path):
    # RUN.fastq beside RUN_R1.fastq is a default extraction of the same
    # single-end reads, not an orphan file retained by the layout.
    from kingfisher import OutputLocation, _check_for_existing_files
    for name in ('RUN_R1.fastq', 'RUN.fastq'):
        (tmp_path / name).write_bytes(b'x')
    skip, outputs = _check_for_existing_files(
        OutputLocation(str(tmp_path)), 'RUN', ['fastq'], False, 'illumina-se')
    assert skip
    assert [os.path.basename(p) for p in outputs] == ['RUN_R1.fastq']


@pytest.mark.parametrize('fmt,expected', [
    ('fastq', ['RUN.bam', 'RUN_f1.fastq', 'RUN_r2.fastq']),
    ('fasta', ['RUN.bam', 'RUN_f1.fasta', 'RUN_r2.fasta']),
])
def test_ngdc_conversion_accepts_bare_gz_fastq(tmp_path, monkeypatch, fmt, expected):
    # NGDC sometimes names FASTQ files with a bare .gz (e.g. CRR467153_f1.gz).
    import gzip
    import kingfisher
    from kingfisher.ngdc import NgdcDownloader

    def fake_download(self, run_id, num_threads, output_directory, **kwargs):
        paths = []
        for name in ('RUN_f1.gz', 'RUN_r2.gz'):
            path = os.path.join(output_directory, name)
            with gzip.open(path, 'wb') as f:
                f.write(b'@r\nACGT\n+\nIIII\n')
            paths.append(path)
        bam = os.path.join(output_directory, 'RUN.bam')
        with open(bam, 'wb') as f:
            f.write(b'bam contents')
        return paths + [bam]

    monkeypatch.setattr(NgdcDownloader, 'download_with_ftp', fake_download)
    monkeypatch.setattr(kingfisher, 'gzip_test_files', lambda files: None)
    kingfisher.download_and_extract_one_run(
        'RUN', download_methods=['ngdc-http'], output_format_possibilities=[fmt],
        output_directory=str(tmp_path))

    assert sorted(p.name for p in tmp_path.iterdir()) == expected
    assert (tmp_path / 'RUN.bam').read_bytes() == b'bam contents'
    assert (tmp_path / expected[1]).read_text().startswith(
        '@r' if fmt == 'fastq' else '>r')


@pytest.mark.parametrize('force', [False, True])
def test_ngdc_conversion_does_not_truncate_existing_output(tmp_path, monkeypatch, force):
    # Existing-output detection does not recognise every NGDC name, so the
    # conversion itself must not overwrite an earlier result without --force.
    import gzip
    import kingfisher
    from kingfisher.ngdc import NgdcDownloader

    (tmp_path / 'RUN_r1.fastq').write_bytes(b'previous result')

    def fake_download(self, run_id, num_threads, output_directory, **kwargs):
        path = os.path.join(output_directory, 'RUN_r1.fq.gz')
        with gzip.open(path, 'wb') as f:
            f.write(b'@r\nACGT\n+\nIIII\n')
        return [path]

    monkeypatch.setattr(NgdcDownloader, 'download_with_ftp', fake_download)
    monkeypatch.setattr(kingfisher, 'gzip_test_files', lambda files: None)

    def run():
        kingfisher.download_and_extract_one_run(
            'RUN', download_methods=['ngdc-http'], output_format_possibilities=['fastq'],
            output_directory=str(tmp_path), force=force)

    if force:
        run()
        assert (tmp_path / 'RUN_r1.fastq').read_bytes() == b'@r\nACGT\n+\nIIII\n'
        assert not (tmp_path / 'RUN_r1.fq.gz').exists()
    else:
        with pytest.raises(KingfisherException, match='already exist'):
            run()
        assert (tmp_path / 'RUN_r1.fastq').read_bytes() == b'previous result'


@pytest.mark.parametrize('force', [False, True])
def test_existing_custom_layout_output_not_reused(tmp_path, force):
    # R1,R2 and R2,R1 write the same filenames, so existing output cannot show
    # whether it matches the requested stream order.
    from kingfisher import OutputLocation, _check_for_existing_files
    for name in ('RUN_R1.fastq', 'RUN_R2.fastq'):
        (tmp_path / name).write_bytes(b'x')
    args = (OutputLocation(str(tmp_path)), 'RUN', ['fastq'], force, 'custom', 'R2,R1')
    if force:
        assert _check_for_existing_files(*args) == (False, [])
        assert list(tmp_path.iterdir()) == []
    else:
        with pytest.raises(KingfisherException, match='cannot be verified'):
            _check_for_existing_files(*args)
        assert sorted(p.name for p in tmp_path.iterdir()) == ['RUN_R1.fastq', 'RUN_R2.fastq']


def test_existing_output_of_other_builtin_layout_not_reused(tmp_path):
    # 10x-atac-bcl assigns R2 to stream 3; a 10x-gex request must not reuse
    # its R1/I1/R2 as a three-stream set (and silently drop R3).
    from kingfisher import OutputLocation, _check_for_existing_files
    names = ('R1', 'I1', 'R2', 'R3')
    for name in names:
        (tmp_path / 'RUN_{}.fastq'.format(name)).write_bytes(b'x')
    with pytest.raises(KingfisherException, match='different layout'):
        _check_for_existing_files(
            OutputLocation(str(tmp_path)), 'RUN', ['fastq'], False, '10x-gex')
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(
        'RUN_{}.fastq'.format(name) for name in names)


def test_existing_output_of_other_builtin_layout_removed_with_force(tmp_path):
    from kingfisher import OutputLocation, _check_for_existing_files
    for name in ('R1', 'I1', 'R2', 'R3'):
        (tmp_path / 'RUN_{}.fastq'.format(name)).write_bytes(b'x')
    assert _check_for_existing_files(
        OutputLocation(str(tmp_path)), 'RUN', ['fastq'], True, '10x-gex') == (False, [])
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize('style_names', [
    ('RUN_R1.fastq', 'RUN_R2.fastq'),
    ('RUN_S1_R1_001.fastq', 'RUN_S1_R2_001.fastq'),
    ('RUN_mateA.fastq', 'RUN_mateB.fastq'),
])
def test_default_layout_does_not_reuse_retained_orphan_file(tmp_path, style_names):
    # After a read-layout extraction of a paired run, RUN.fastq holds only the
    # orphan reads; reusing it as complete single-end output would drop mates.
    from kingfisher import OutputLocation, _check_for_existing_files
    for name in style_names + ('RUN.fastq',):
        (tmp_path / name).write_bytes(b'x')
    with pytest.raises(KingfisherException, match='orphan reads'):
        _check_for_existing_files(OutputLocation(str(tmp_path)), 'RUN', ['fastq'], False)
    assert len(list(tmp_path.iterdir())) == 3


def test_default_layout_still_reuses_single_end_output(tmp_path):
    from kingfisher import OutputLocation, _check_for_existing_files
    (tmp_path / 'RUN.fastq').write_bytes(b'x')
    (tmp_path / 'RUN_f1.fastq.gz').write_bytes(b'x')  # other format, ignored
    skip, outputs = _check_for_existing_files(
        OutputLocation(str(tmp_path)), 'RUN', ['fastq'], False)
    assert skip
    assert [os.path.basename(p) for p in outputs] == ['RUN.fastq']


def test_ngdc_conversion_rejects_duplicate_destinations(tmp_path, monkeypatch):
    # .fastq.gz and .fq.gz of the same stem both normalise to .fastq.
    import gzip
    import kingfisher
    from kingfisher.ngdc import NgdcDownloader

    def fake_download(self, run_id, num_threads, output_directory, **kwargs):
        paths = []
        for name in ('RUN_f1.fastq.gz', 'RUN_f1.fq.gz'):
            path = os.path.join(output_directory, name)
            with gzip.open(path, 'wb') as f:
                f.write(name.encode())
            paths.append(path)
        return paths

    monkeypatch.setattr(NgdcDownloader, 'download_with_ftp', fake_download)
    monkeypatch.setattr(kingfisher, 'gzip_test_files', lambda files: None)
    with pytest.raises(KingfisherException, match='same output filename'):
        kingfisher.download_and_extract_one_run(
            'RUN', download_methods=['ngdc-http'], output_format_possibilities=['fastq'],
            output_directory=str(tmp_path))
    assert sorted(p.name for p in tmp_path.iterdir()) == ['RUN_f1.fastq.gz', 'RUN_f1.fq.gz']


@pytest.mark.parametrize('fmt,out_name,first_line', [
    ('fastq', 'RUN_1.fastq', '@r'),
    ('fasta', 'RUN_1.fasta', '>r'),
    ('fasta.gz', 'RUN_1.fasta.gz', '>r'),
])
def test_ena_conversion_output_contents(tmp_path, monkeypatch, fmt, out_name, first_line):
    import gzip
    import kingfisher
    from kingfisher.ena import EnaDownloader

    def fake_download(self, run_id, num_threads, output_directory, check_md5sums=False):
        path = os.path.join(output_directory, 'RUN_1.fastq.gz')
        with gzip.open(path, 'wb') as f:
            f.write(b'@r\nACGT\n+\nIIII\n')
        return [path]

    monkeypatch.setattr(EnaDownloader, 'download_with_curl', fake_download)
    kingfisher.download_and_extract_one_run(
        'RUN', download_methods=['ena-ftp'], output_format_possibilities=[fmt],
        output_directory=str(tmp_path))
    assert sorted(p.name for p in tmp_path.iterdir()) == [out_name]
    opener = gzip.open if out_name.endswith('.gz') else open
    with opener(str(tmp_path / out_name), 'rt') as f:
        lines = f.read().splitlines()
    assert lines[0] == first_line
    assert lines[1] == 'ACGT'
    assert len(lines) == (4 if fmt == 'fastq' else 2)


def test_failed_conversion_leaves_no_partial_output(tmp_path, monkeypatch):
    # A truncated destination would be reused as complete output next time.
    import gzip
    import kingfisher
    from kingfisher.ena import EnaDownloader

    def fake_download(self, run_id, num_threads, output_directory, check_md5sums=False):
        # A truncated gzip stream: pigz writes some output, then fails.
        import random
        rng = random.Random(0)
        data = gzip.compress(''.join(
            '@r{}\n{}\n+\n{}\n'.format(i, ''.join(rng.choice('ACGT') for _ in range(100)), 'I' * 100)
            for i in range(20000)).encode())
        path = os.path.join(output_directory, 'RUN.fastq.gz')
        with open(path, 'wb') as f:
            f.write(data[:len(data) // 2])
        return [path]

    monkeypatch.setattr(EnaDownloader, 'download_with_curl', fake_download)
    # Simulate a failure during conversion (e.g. disk full) rather than at
    # download verification.
    monkeypatch.setattr(kingfisher, 'gzip_test_files', lambda files: None)
    with pytest.raises(KingfisherException, match='Format conversion failed'):
        kingfisher.download_and_extract_one_run(
            'RUN', download_methods=['ena-ftp'], output_format_possibilities=['fastq'],
            output_directory=str(tmp_path))
    assert sorted(p.name for p in tmp_path.iterdir()) == ['RUN.fastq.gz']
