//! End to end: an ingest started in the GUI and stopped elsewhere, through the management API
//! as the web interface does.
//!
//! The GUI follows silently: the foreground ingest goes away, no error shows, and a stop
//! confirmation that was open closes by itself. The ingest share, its mount and its temporary
//! account go as they do when the GUI stops it. See `e2e_common` for how the tests run.
#![cfg(test)]
#![cfg(feature = "e2e")]

mod e2e_common;

use std::time::Duration;

use e2e_common::{
    AppHarness, click_button, gui, has_button, has_text, mgmt_api_stop, sign_in, start_ingest,
    wait_ingest_gone, wait_until,
};

/// The toast the GUI shows when stopping fails
const STOP_FAILED: &str = "Could not stop the ingest share.";

/// Wait until the GUI no longer shows the ingest of `session` and offers to start a new one,
/// then check that it reported no error
fn wait_for_gui_to_drop(harness: &mut AppHarness, session: &str) {
    let share_marker = format!("share={session}-");
    wait_until(
        harness,
        "the GUI to drop the ingest stopped elsewhere",
        Duration::from_secs(60),
        |h| !has_text(h, &share_marker) && has_button(h, "Start Ingest"),
    );
    assert!(!has_text(harness, STOP_FAILED));
    assert!(!has_text(harness, "Error"));
}

#[test]
fn an_ingest_stopped_from_the_web_goes_away_in_the_gui() {
    let mut harness = gui();
    sign_in(&mut harness, "clausen", "1234");
    let ingest = start_ingest(&mut harness, "testproject");

    assert_eq!(mgmt_api_stop("clausen", &ingest.share_id), 204);

    wait_for_gui_to_drop(&mut harness, &ingest.session);
    wait_ingest_gone(&ingest);
}

#[test]
fn a_stop_confirmation_closes_when_the_ingest_is_stopped_from_the_web() {
    let mut harness = gui();
    sign_in(&mut harness, "clausen", "1234");
    let ingest = start_ingest(&mut harness, "testproject");

    click_button(&mut harness, "Stop Ingest");
    wait_until(
        &mut harness,
        "the confirmation",
        Duration::from_secs(10),
        |h| has_text(h, "Stop ingest?"),
    );

    assert_eq!(mgmt_api_stop("clausen", &ingest.share_id), 204);

    wait_until(
        &mut harness,
        "the confirmation to close",
        Duration::from_secs(60),
        |h| !has_text(h, "Stop ingest?"),
    );
    wait_for_gui_to_drop(&mut harness, &ingest.session);
    wait_ingest_gone(&ingest);
}
