// REQ-VG-031. Compile after the WS-02 history application profile.
capability Format {
  fn decimal(n: int) -> text;
  fn trim(s: text) -> text;
  fn canonical(fields: [Member]) -> text;
  fn diagnostic(source: bytes, error: Diagnostic) -> text;
}

record Total { name: text, value: i64, unit: text, available: bool, status: text }
record Measure {
  name: text, numerator: f64, denominator: i64, unit: text,
  available: bool, status: text, value: Option<f64>
}
record Cost { name: text, wall_time: Measure, peak_rss: Measure, available: bool, status: text }
record Metrics {
  escapes: Total, automated_prevention: Measure, recurrence: Measure, rule_effectiveness: Measure,
  false_positive_proportion: Measure, mutation_score: Measure, time_to_prevention: Measure,
  execution_cost: Cost, cross_project_yield: Measure, assurance_debt: Total, completeness: Measure
}
record Summary { schema_version: int, composite_score_enabled: bool, observation_count: int, metrics: Metrics }
record Outcome { reply: Reply, report: Option<Summary> }
record Sums { counters: Map<text,i64>, samples: Map<text,f64> }

// REQ-VG-031-02. Use a distinct accumulator for fractional samples.
fn counter(s: Sums, key: text) -> i64 {
  match Map::get(s.counters, key) {
    Option::Some(n) { return n; }
    Option::None { return 0i64; }
  }
}

fn sample(s: Sums, key: text) -> f64 {
  match Map::get(s.samples, key) {
    Option::Some(n) { return n; }
    Option::None { return 0.0; }
  }
}

fn accumulate(s: Sums, fields: [Member]) -> Sums {
  var counters = s.counters;
  var samples = s.samples;
  for field in fields {
    let key = field.key;
    let measured = key == "wall_time_s" || key == "peak_rss_kb" || key == "time_to_prevention_s";
    match field.value {
      FieldValue::Integer(n) {
        if measured {
          samples = Map::set(samples, key, sample(s, key) + F64::from_i64(n));
        } else {
          counters = Map::set(counters, key, counter(s, key) + n);
        }
      }
      FieldValue::Decimal(x) {
        if measured { samples = Map::set(samples, key, sample(s, key) + x); }
      }
      FieldValue::String(ignored) {}
      FieldValue::Boolean(ignored) {}
      FieldValue::Other(ignored) {}
    }
  }
  return Sums { counters: counters, samples: samples };
}

fn measured_status(available: bool) -> text {
  if available { return "measured"; }
  return "unavailable";
}

fn total(name: text, n: i64) -> Total {
  return Total { name: name, value: n, unit: "count", available: true, status: "measured" };
}

fn rounded(n: f64, scale: f64) -> f64 {
  return F64::from_i64(I64::round_f64(n * scale)) / scale;
}

fn measure(name: text, n: f64, d: i64, unit: text) -> Measure {
  let available = d > 0i64;
  var value = Option<f64>::None;
  if available { value = Option<f64>::Some(rounded(n / F64::from_i64(d), 1000000.0)); }
  return Measure { name: name, numerator: n, denominator: d, unit: unit,
    available: available, status: measured_status(available), value: value };
}

fn ratio(name: text, n: i64, d: i64) -> Measure {
  return measure(name, F64::from_i64(n), d, "ratio");
}

fn cost(s: Sums) -> Cost {
  let count = counter(s, "cost_samples");
  return Cost {
    name: "execution_cost",
    wall_time: measure("execution_wall_time", rounded(sample(s, "wall_time_s"), 1000.0), count, "s"),
    peak_rss: measure("execution_peak_rss", rounded(sample(s, "peak_rss_kb"), 1000.0), count, "kB"),
    available: count > 0i64, status: measured_status(count > 0i64)
  };
}

fn metrics(s: Sums) -> Metrics {
  let escapes = counter(s, "escapes_total");
  let positives = counter(s, "false_positives");
  let killed = counter(s, "mutants_killed");
  return Metrics {
    escapes: total("escapes", escapes),
    automated_prevention: ratio("automated_prevention", counter(s, "escapes_prevented"), escapes),
    recurrence: ratio("recurrence", counter(s, "escapes_reopened"), counter(s, "escapes_closed")),
    rule_effectiveness: ratio("rule_effectiveness", counter(s, "negative_fixtures_killed"), counter(s, "negative_fixtures_total")),
    false_positive_proportion: ratio("false_positive_proportion", positives, positives + counter(s, "confirmed_defects")),
    mutation_score: ratio("mutation_score", killed, killed + counter(s, "mutants_survived")),
    time_to_prevention: measure("time_to_prevention", rounded(sample(s, "time_to_prevention_s"), 1000.0), counter(s, "prevention_samples"), "s"),
    execution_cost: cost(s),
    cross_project_yield: ratio("cross_project_yield", counter(s, "consumers_detecting"), counter(s, "consumers_eligible")),
    assurance_debt: total("assurance_debt", counter(s, "debt_open")),
    completeness: ratio("completeness", counter(s, "obligations_completed"), counter(s, "obligations_expected"))
  };
}

// REQ-VG-031-01. Keep original field values in the identity comparison.
fn identifier(fields: [Member], fmt: Format) -> text {
  for field in fields {
    if field.key == "observation_id" {
      match field.value {
        FieldValue::String(value) { return fmt.trim(value); }
        else { return ""; }
      }
    }
  }
  return "";
}

fn rejected(reply: Reply) -> Outcome {
  return Outcome { reply: reply, report: Option<Summary>::None };
}

fn failed(lines: text) -> Outcome {
  return rejected(Reply { status: 1, line: lines });
}

fn conflict(id: text) -> text {
  return Text::concat("[FAIL] Conflicting duplicate observation_id '", Text::concat(id, "'.\n"));
}

// REQ-VG-031-03. Emit input diagnostics before record policy failures.
fn history_report(names: [text], host: History, codec: Codec, fmt: Format) -> Outcome {
  var seen = Map<text,text>::empty();
  var sums = Sums { counters: Map<text,i64>::empty(), samples: Map<text,f64>::empty() };
  var syntax = "";
  var errors = "";
  var index = 0;
  for name in names {
    match host.read(index) {
      Reading::Denied { return rejected(failure("denied")); }
      Reading::Fault { return rejected(failure("input")); }
      Reading::Limit { return rejected(failure("limit")); }
      Reading::Data(data) {
        match document(data, codec) {
          Document::Encoding { return rejected(failure("encoding")); }
          Document::Limit { return rejected(failure("limit")); }
          Document::Fault { return rejected(failure("input")); }
          Document::Skip {}
          Document::Syntax(problem) {
            let prefix = Text::concat(Text::concat("[FAIL] ", name), ": unreadable history observation (");
            syntax = Text::concat(syntax, Text::concat(prefix, Text::concat(fmt.diagnostic(data, problem), ")\n")));
          }
          Document::Object(fields) {
            let id = identifier(fields, fmt);
            if id == "" {
              errors = Text::concat(errors, "[FAIL] Observation record missing non-empty 'observation_id'.\n");
            } else {
              let record_key = fmt.canonical(fields);
              match Map::get(seen, id) {
                Option::None {
                  seen = Map::set(seen, id, record_key);
                  sums = accumulate(sums, fields);
                }
                Option::Some(previous) {
                  if previous != record_key { errors = Text::concat(errors, conflict(id)); }
                }
              }
            }
          }
        }
      }
    }
    index = index + 1;
  }
  if syntax != "" || errors != "" { return failed(Text::concat(syntax, errors)); }
  let count = Map::len(seen);
  let summary = Summary { schema_version: 1, composite_score_enabled: false, observation_count: count, metrics: metrics(sums) };
  let prefix = Text::concat("[PASS] Assurance history summarised (", fmt.decimal(count));
  let line = Text::concat(prefix, " observation(s), 11 metric(s)).\n");
  return Outcome { reply: Reply { status: 0, line: line }, report: Option<Summary>::Some(summary) };
}

fn report(args: [text], host: History, codec: Codec, fmt: Format) -> Outcome {
  match request_for(args) {
    Option::None { return rejected(Reply { status: 2, line: "[FAIL] usage\n" }); }
    Option::Some(request) {
      match host.open(request) {
        Listing::Names(names) { return history_report(names, host, codec, fmt); }
        Listing::Denied { return rejected(failure("denied")); }
        Listing::Fault { return rejected(failure("input")); }
        Listing::Limit { return rejected(failure("limit")); }
      }
    }
  }
}
