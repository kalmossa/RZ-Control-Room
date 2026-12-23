import adapter from '@sveltejs/adapter-node';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';

export default defineConfig({
	define: { __LANG__: JSON.stringify(process.env.DEMO_LANG === 'en' ? 'en' : 'fr') },
	server: { host: '127.0.0.1', port: 5180, strictPort: true },
	plugins: [
		sveltekit({
			compilerOptions: {
				runes: ({ filename }) => (filename.split(/[/\\]/).includes('node_modules') ? undefined : true)
			},
			adapter: adapter(),
			// La démo en ligne vit dans un sous-dossier : https://…github.io/RZ-Control-Room
			paths: { base: (process.env.BASE_PATH ?? '') as '' | `/${string}`, relative: false }
		})
	]
});
