// REQ-VG-037-01, REQ-VG-037-02. Reject missing, stale and failed checks.
fn accept(exists: bool, same_revision: bool, passed: bool) -> bool {
  return exists && same_revision && passed;
}
