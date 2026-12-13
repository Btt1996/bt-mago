/** @type {import('next').NextConfig} */
module.exports = {
  // Small self-contained server for the Docker/Railway image (0.5 GB RAM).
  output: 'standalone',
  // Next's gzip compression can buffer the /api/chat/stream SSE response.
  // Off for the proof; revisit only with a live unbuffered-streaming test.
  compress: false,
};
