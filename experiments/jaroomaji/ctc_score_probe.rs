//! JSONL forced scoring probe: place under Setsuna crates/engine/examples/.
use anyhow::{bail, ensure, Result};
use serde::Deserialize;
use setsuna_artifact::CtcNatManifest;
use setsuna_engine::pipeline::{artifact_load::{self, Model}, ctc_score, proposal};
use std::{io::{self, BufRead, Write}, path::Path, time::Instant};

#[derive(Deserialize)]
struct Request {
    id: u32,
    reading: String,
    #[serde(default)]
    context: String,
    candidates: Vec<String>,
}

fn main() -> Result<()> {
    let manifest = std::env::args().nth(1).ok_or_else(|| anyhow::anyhow!("provide manifest"))?;
    let manifest = CtcNatManifest::load(Path::new(&manifest))?;
    let (tokenizer, model) = artifact_load::load(&manifest)?;
    let Model::Ctc(mut runner) = model else { bail!("expected CTC model"); };
    let cfg = manifest.decode_defaults;
    let mut stdout = io::stdout().lock();
    writeln!(stdout, "{{\"ready\":true}}")?;
    for line in io::stdin().lock().lines() {
        let req: Request = serde_json::from_str(&line?)?;
        ensure!((1..=1024).contains(&req.candidates.len()), "candidate limit");
        let start = Instant::now();
        let encoded = proposal::encode(&tokenizer, manifest.max_seq_len, cfg.max_context.unwrap_or(64), &req.context, &req.reading)?;
        let tokens: Vec<Vec<u32>> = req.candidates.iter().map(|s| {
            let mut seq = Vec::new();
            for c in s.chars() {
                tokenizer.encode_with_byte_fallback_into(c.encode_utf8(&mut [0;4]), &mut seq);
            }
            seq
        }).collect();
        let mut ids: Vec<_> = tokens.iter().flatten().copied().collect();
        ids.sort_unstable();
        ids.dedup();
        let lp = runner.token_log_probs(&tokenizer, encoded, cfg.vocab_blacklist.as_deref().unwrap_or(&[]), &ids, Default::default())?;
        let forward = ctc_score::Forward::new(&lp);
        let scores: Vec<_> = tokens.iter().map(|t| forward.log_likelihood(t)).collect();
        writeln!(stdout, "{}", serde_json::json!({"id": req.id, "scores": scores, "ms": start.elapsed().as_secs_f64()*1000.}))?;
    }
    Ok(())
}
