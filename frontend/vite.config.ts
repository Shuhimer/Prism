import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [
    react(),
    {
      name: 'precompress-ui-assets',
      apply: 'build',
      generateBundle: {
        order: 'post',
        async handler(_options, bundle) {
          for (const file of Object.values(bundle)) {
            if (!/^assets\/.*\.(js|css|json)$/.test(file.fileName)) continue;
            const source = file.type === 'chunk' ? file.code : file.source;
            if (source.length < 1024) continue;
            const body = new Response(typeof source === 'string' ? source : new Uint8Array(source)).body!;
            const compressed = await new Response(body.pipeThrough(new CompressionStream('gzip'))).arrayBuffer();
            this.emitFile({type: 'asset', fileName: file.fileName + '.gz', source: new Uint8Array(compressed)});
          }
        },
      },
    },
  ],
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('node_modules/echarts') || id.includes('node_modules/zrender')) return 'echarts';
        },
      },
    },
  },
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
});
