//! End to end: logging out of the GUI with an ingest still running, and choosing to stop it.
//!
//! "Stop and log out" stops the user's ingest shares, then logs out; the ingest share, its
//! mount and its temporary account go as they do with "Stop Ingest". See `e2e_common` for how
//! the tests run.
#![cfg(test)]
#![cfg(feature = "e2e")]

mod e2e_common;

use std::time::Duration;

use e2e_common::{
    click_button, gui, has_button, has_text, sign_in, start_ingest, wait_ingest_gone, wait_until,
};

#[test]
fn stop_and_log_out() {
    let mut harness = gui();
    sign_in(&mut harness, "clausen", "1234");
    let ingest = start_ingest(&mut harness, "testproject");

    click_button(&mut harness, "Log out");
    wait_until(
        &mut harness,
        "the question about the running ingest",
        Duration::from_secs(10),
        |h| has_text(h, "Log out?"),
    );
    click_button(&mut harness, "Stop and log out");
    wait_until(
        &mut harness,
        "the GUI to log out",
        Duration::from_secs(60),
        |h| has_button(h, "Log in"),
    );
    wait_ingest_gone(&ingest);
}
