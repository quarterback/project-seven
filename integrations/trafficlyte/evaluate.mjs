// Use the compiled, pinned upstream SDK, not a duplicate implementation.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

try {
  const sdk = await import(pathToFileURL(resolve(process.argv[2])).href);
  const input = JSON.parse(readFileSync(0, 'utf8'));
  const receipt = sdk.evaluate(input);
  process.stdout.write(JSON.stringify(receipt) + '\n');
} catch (error) {
  console.error(error.message);
  process.exitCode = 2;
}
