// Online, the dashboard is plain files that the Python app serves behind its login (backend/app/website.py builds them).
const online = process.env.NEXT_PUBLIC_ONLINE === "1";

export default online ? { output: "export" } : { distDir: ".next-dev" }; // apart, so a build never disturbs a running dashboard
