PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS accounts (
    id TEXT PRIMARY KEY,
    handle TEXT NOT NULL,
    name TEXT NOT NULL,
    platform TEXT NOT NULL,
    platform_key TEXT NOT NULL,
    role_label TEXT,
    fans INTEGER DEFAULT 0,
    notes_count INTEGER DEFAULT 0,
    likes_collects INTEGER DEFAULT 0,
    avatar_url TEXT,
    status TEXT DEFAULT 'active',
    bio TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS assets (
    id TEXT PRIMARY KEY,
    account_id TEXT REFERENCES accounts(id),
    type TEXT NOT NULL,
    title TEXT NOT NULL,
    subtitle TEXT,
    local_path TEXT NOT NULL,
    cdn_url TEXT,
    aspect_ratio TEXT DEFAULT '3:4',
    prompt TEXT,
    metrics_summary TEXT,
    is_benchmark INTEGER DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS posts (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(id),
    platform TEXT NOT NULL,
    title TEXT NOT NULL,
    subtitle TEXT,
    content TEXT,
    tags TEXT,
    status TEXT NOT NULL,
    cover_asset_id TEXT REFERENCES assets(id),
    post_url TEXT,
    published_at DATETIME,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS post_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id TEXT NOT NULL REFERENCES posts(id),
    check_time DATETIME NOT NULL,
    views INTEGER DEFAULT 0,
    likes INTEGER DEFAULT 0,
    collects INTEGER DEFAULT 0,
    comments INTEGER DEFAULT 0,
    shares INTEGER DEFAULT 0,
    insight_note TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS publish_jobs (
    id TEXT PRIMARY KEY,
    platform TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL,
    public_url TEXT,
    abstract TEXT,
    tags TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_posts_account ON posts(account_id);
CREATE INDEX IF NOT EXISTS idx_posts_status ON posts(status);
CREATE INDEX IF NOT EXISTS idx_assets_type ON assets(type);
CREATE INDEX IF NOT EXISTS idx_metrics_post ON post_metrics(post_id);
CREATE INDEX IF NOT EXISTS idx_publish_jobs_status ON publish_jobs(status);
