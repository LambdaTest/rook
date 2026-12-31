// The ledger-ui hook with the browser on LambdaTest. Everything else is the same, so this file only
// turns cloud mode on and hands over to ledger-ui.mjs, which must sit next to it.
// Needs LT_USERNAME and LT_ACCESS_KEY in the environment and the "ledger-local" tunnel running.
process.env.LT_CLOUD = "1";
await import("./ledger-ui.mjs");
