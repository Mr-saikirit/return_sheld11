import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ command, mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  if (command === 'build' && !env.VITE_API_URL?.trim()) {
    throw new Error('Set VITE_API_URL to the deployed ReturnShield API base before building.');
  }

  return {
    base: command === 'build' ? '/merchant/' : '/',
    plugins: [react()],
    server: {
      port: 5174,
      host: true,
    },
  };
});
