#!/usr/bin/env node


// This script launches all demo provider microservices directly
const { spawn } = require('child_process');
const path = require('path');

const providers = [
  'node_macro.js',
  'node_microstructure.js',
  'node_sentiment.js',
];

const children = [];

providers.forEach((provider) => {
  const providerPath = path.join(__dirname, provider);
  const child = spawn('node', [providerPath], {
    stdio: 'inherit',
    env: process.env,
  });
  children.push(child);
  child.on('close', (code) => {
    console.log(`Provider ${provider} exited with code ${code}`);
  });
});

process.on('SIGINT', () => {
  children.forEach(child => child.kill());
  process.exit();
});
