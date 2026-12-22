import {runBrowserPairing} from './vendor/ws/packages/mcp-server/dist/exports.js'
try {
  await runBrowserPairing({openBrowser:false, onListening: url => console.log(url)})
  process.exit(0)
} catch { process.exit(1) }
