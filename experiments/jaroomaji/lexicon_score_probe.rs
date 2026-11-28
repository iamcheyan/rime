//! Place under Setsuna crates/ime-core/examples/; independent word/connection costs.
use anyhow::{ensure, Result};
use serde::Deserialize;
use setsuna_core::lexicon::Lexicon;
use std::{io::{self, BufRead}, path::Path, time::Instant};
#[derive(Deserialize)]
struct Request { id: usize, reading: String, candidates: Vec<String> }
fn main() -> Result<()> {
    let file = std::env::args().nth(1).expect("lexicon path");
    let lex = Lexicon::open(Path::new(&file))?;
    println!("{{\"ready\":true}}");
    for line in io::stdin().lock().lines() {
        let req: Request = serde_json::from_str(&line?)?;
        ensure!(req.candidates.len() <= 32, "too many candidates");
        let start = Instant::now();
        let costs: Vec<_> = req.candidates.iter().map(|s| lex.cost(s, &req.reading)).collect();
        println!("{}", serde_json::json!({"id":req.id,"costs":costs,"ms":start.elapsed().as_secs_f64()*1000.}));
    }
    Ok(())
}
