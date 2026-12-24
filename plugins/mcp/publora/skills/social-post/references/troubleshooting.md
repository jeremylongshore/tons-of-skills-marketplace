# Troubleshooting (social-post)

## Troubleshooting

| Platform | Error | Solution |
|----------|-------|----------|
| YouTube | "Video required" | Attach a video file |
| YouTube | "Account disconnected" | Reconnect via dashboard |
| Facebook | "Page not found" | Verify page connection |
| Facebook | "Token expired" | Reconnect page in dashboard |
| Mastodon | "Content too long" | Shorten to under 500 chars |
| Mastodon | "Too many images" | Reduce to 4 or fewer |
| All | Rate limit errors | Wait and retry |

> The 512 MB figure that used to appear here belongs to the dashboard's `/media/process-video` multipart endpoint. API and MCP uploads are presigned and use the platform ceilings above.
