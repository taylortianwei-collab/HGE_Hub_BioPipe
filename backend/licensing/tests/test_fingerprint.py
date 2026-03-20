from licensing import fingerprint


def test_get_machine_id_uses_override_env(monkeypatch):
    monkeypatch.setenv("BIOPIPE_MACHINE_ID", "override-machine-id")

    assert fingerprint.get_machine_id() == "override-machine-id"


def test_generate_machine_fingerprint_is_consistent(monkeypatch):
    monkeypatch.setenv("BIOPIPE_MACHINE_ID", "stable-machine")
    monkeypatch.setattr(fingerprint, "_get_cpu_info", lambda: "cpu-fixed")
    monkeypatch.setattr(fingerprint, "_get_disk_serial", lambda: "disk-fixed")

    fp1 = fingerprint.generate_machine_fingerprint()
    fp2 = fingerprint.generate_machine_fingerprint()

    assert fp1 == fp2
    assert len(fp1) == 64


def test_generate_machine_fingerprint_changes_when_machine_changes(monkeypatch):
    monkeypatch.setattr(fingerprint, "_get_cpu_info", lambda: "cpu-fixed")
    monkeypatch.setattr(fingerprint, "_get_disk_serial", lambda: "disk-fixed")

    monkeypatch.setenv("BIOPIPE_MACHINE_ID", "machine-a")
    fingerprint_a = fingerprint.generate_machine_fingerprint()

    monkeypatch.setenv("BIOPIPE_MACHINE_ID", "machine-b")
    fingerprint_b = fingerprint.generate_machine_fingerprint()

    assert fingerprint_a != fingerprint_b
