// Render the same data and raw licence imports the desktop uses. No HTTP listener.
import { createServer } from 'vite'
import { mkdir, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('../', import.meta.url))
const output = process.argv[2]
if (!output) throw new Error('Supply a new output directory for the eight offline documents.')
const server = await createServer({
  root,
  configFile: false,
  envDir: false,
  server: { middlewareMode: true, hmr: false, watch: null, fs: { allow: [path.resolve(root, '../..')] } },
  optimizeDeps: { noDiscovery: true }
})
try {
  const { documents } = await server.ssrLoadModule('/src/documents.ts')
  const { agreementLabel } = await server.ssrLoadModule('/src/preferences.ts')
  const keys = ['terms', 'usage', 'privacy', 'security', 'mit', 'third', 'limits', 'help']
  if (Object.keys(documents).join() !== keys.join()) throw new Error('Review the offline document list.')
  await mkdir(output)
  for (const [index, key] of keys.entries()) {
    const { title, sections, notices = [] } = documents[key]
    const lines = [title]
    if (key === 'terms' || key === 'usage') lines.push(agreementLabel)
    for (const [heading, text] of [...sections, ...notices]) lines.push(heading + '\n' + text)
    const content = lines.join('\n\n').replaceAll('\r\n', '\n').trimEnd() + '\n'
    await writeFile(path.join(output, `0${index + 1}-${key}.txt`), content, { flag: 'wx' })
  }
} finally {
  await server.close()
}
