#!/usr/bin/env node
const fs = require("fs");
const path = require("path");

const api = (process.env.LINK2FILE_API || "").trim().replace(/\/$/, "");
const out = path.join(__dirname, "..", "web", "config.js");
const body = `/** Generated at build — do not edit on Vercel. */\nwindow.LINK2FILE_API = ${JSON.stringify(api)};\n`;
fs.writeFileSync(out, body, "utf8");
console.log("wrote config.js LINK2FILE_API=", api || "(same origin)");