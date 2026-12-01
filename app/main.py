"""
Main FastAPI application for AI Code Reviewer
"""

from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
import uvicorn
import os
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.logging import setup_logging
from app.api.v1.api import api_router
from app.core.database import init_db
from app.core.redis import init_redis


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    setup_logging()
    await init_db()
    await init_redis()
    yield
    # Shutdown
    # Cleanup code here if needed


def create_app() -> FastAPI:
    """Create and configure FastAPI application"""
    
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="AI-powered code review system for API connections",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan
    )
    
    # Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.ALLOWED_HOSTS
    )
    
    # Include API routes
    app.include_router(api_router, prefix="/api/v1")
    
    # Mount static files
    app.mount("/static", StaticFiles(directory="app/static"), name="static")
    
    # Root endpoint
    @app.get("/", response_class=HTMLResponse)
    async def root():
        return """
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>AI Code Reviewer</title>
            <style>
                * { margin: 0; padding: 0; box-sizing: border-box; }
                body {
                    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
                    background: #0b0f1a;
                    color: #e6e9f0;
                    min-height: 100vh;
                }
                .hero {
                    text-align: center;
                    padding: 96px 24px 64px;
                    background: radial-gradient(ellipse at top, #1a2340 0%, #0b0f1a 60%);
                }
                .badge {
                    display: inline-block;
                    padding: 6px 16px;
                    border-radius: 999px;
                    background: rgba(99, 102, 241, 0.15);
                    border: 1px solid rgba(99, 102, 241, 0.4);
                    color: #a5b4fc;
                    font-size: 13px;
                    font-weight: 600;
                    letter-spacing: 0.05em;
                    text-transform: uppercase;
                    margin-bottom: 24px;
                }
                h1 {
                    font-size: clamp(36px, 6vw, 60px);
                    font-weight: 800;
                    letter-spacing: -0.03em;
                    background: linear-gradient(90deg, #818cf8, #c084fc, #f472b6);
                    -webkit-background-clip: text;
                    background-clip: text;
                    -webkit-text-fill-color: transparent;
                    margin-bottom: 20px;
                }
                .tagline {
                    font-size: 18px;
                    color: #9aa3b8;
                    max-width: 640px;
                    margin: 0 auto 36px;
                    line-height: 1.6;
                }
                .cta {
                    display: inline-flex;
                    gap: 12px;
                }
                .btn {
                    padding: 14px 32px;
                    border-radius: 12px;
                    font-weight: 600;
                    font-size: 15px;
                    text-decoration: none;
                    transition: transform 0.15s ease, box-shadow 0.15s ease;
                }
                .btn-primary {
                    background: linear-gradient(90deg, #6366f1, #8b5cf6);
                    color: #fff;
                    box-shadow: 0 8px 24px rgba(99, 102, 241, 0.35);
                }
                .btn-primary:hover { transform: translateY(-2px); box-shadow: 0 12px 32px rgba(99, 102, 241, 0.45); }
                .btn-ghost {
                    background: rgba(255,255,255,0.06);
                    border: 1px solid rgba(255,255,255,0.12);
                    color: #e6e9f0;
                }
                .btn-ghost:hover { background: rgba(255,255,255,0.1); }
                .section { max-width: 1100px; margin: 0 auto; padding: 48px 24px; }
                .section-title {
                    font-size: 28px;
                    font-weight: 700;
                    margin-bottom: 8px;
                }
                .section-sub { color: #9aa3b8; margin-bottom: 32px; }
                .features {
                    display: grid;
                    grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
                    gap: 20px;
                }
                .feature {
                    background: rgba(255,255,255,0.04);
                    border: 1px solid rgba(255,255,255,0.08);
                    border-radius: 16px;
                    padding: 28px 24px;
                    transition: border-color 0.15s ease, transform 0.15s ease;
                }
                .feature:hover { border-color: rgba(129,140,248,0.5); transform: translateY(-3px); }
                .feature .icon { font-size: 28px; margin-bottom: 14px; }
                .feature h3 { font-size: 17px; margin-bottom: 8px; }
                .feature p { font-size: 14px; color: #9aa3b8; line-height: 1.6; }
                .endpoints {
                    display: grid;
                    grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
                    gap: 16px;
                }
                .endpoint {
                    display: flex;
                    align-items: center;
                    gap: 16px;
                    background: rgba(255,255,255,0.04);
                    border: 1px solid rgba(255,255,255,0.08);
                    border-radius: 14px;
                    padding: 20px;
                    text-decoration: none;
                    color: inherit;
                    transition: border-color 0.15s ease, background 0.15s ease;
                }
                .endpoint:hover { border-color: rgba(129,140,248,0.6); background: rgba(99,102,241,0.08); }
                .method {
                    font-weight: 700;
                    font-size: 12px;
                    padding: 5px 10px;
                    border-radius: 8px;
                    min-width: 52px;
                    text-align: center;
                }
                .method.post { background: rgba(52, 211, 153, 0.15); color: #34d399; }
                .method.get { background: rgba(96, 165, 250, 0.15); color: #60a5fa; }
                .endpoint .path { font-family: 'SF Mono', Menlo, monospace; font-size: 14px; }
                .endpoint .desc { font-size: 12px; color: #9aa3b8; margin-top: 4px; }
                .footer {
                    text-align: center;
                    padding: 40px 24px;
                    color: #6b7280;
                    font-size: 13px;
                    border-top: 1px solid rgba(255,255,255,0.06);
                }
                .footer a { color: #a5b4fc; text-decoration: none; }
                .footer a:hover { text-decoration: underline; }
            </style>
        </head>
        <body>
            <div class="hero">
                <div class="badge">AI-Powered Code Intelligence</div>
                <h1>AI Code Reviewer</h1>
                <p class="tagline">
                    Catch security flaws, performance bottlenecks, and outdated API usage
                    before they reach production. Powered by open-source language models
                    running entirely on your infrastructure.
                </p>
                <div class="cta">
                    <a class="btn btn-primary" href="/docs">Explore the API</a>
                    <a class="btn btn-ghost" href="/api/v1/versions">View API Versions</a>
                </div>
            </div>

            <div class="section">
                <h2 class="section-title">Why teams choose it</h2>
                <p class="section-sub">First-pass review in seconds, so humans focus on what matters.</p>
                <div class="features">
                    <div class="feature">
                        <div class="icon">🛡️</div>
                        <h3>Security Analysis</h3>
                        <p>Flags risky patterns like hardcoded secrets, unsafe HTTP calls, and dangerous functions automatically.</p>
                    </div>
                    <div class="feature">
                        <div class="icon">⚡</div>
                        <h3>Performance Insights</h3>
                        <p>Surfaces efficiency issues and suggests concrete optimizations with priority scoring.</p>
                    </div>
                    <div class="feature">
                        <div class="icon">🔌</div>
                        <h3>API Version Intelligence</h3>
                        <p>Detects API usage in your code and recommends current, supported versions with migration guidance.</p>
                    </div>
                    <div class="feature">
                        <div class="icon">🏠</div>
                        <h3>Self-Hosted & Private</h3>
                        <p>Runs on open-weight models — your code never leaves your infrastructure.</p>
                    </div>
                </div>
            </div>

            <div class="section">
                <h2 class="section-title">API Endpoints</h2>
                <p class="section-sub">Click any endpoint to try it in the interactive docs.</p>
                <div class="endpoints">
                    <a class="endpoint" href="/docs#/default/submit_review_api_v1_review_post">
                        <span class="method post">POST</span>
                        <div>
                            <div class="path">/api/v1/review</div>
                            <div class="desc">Submit code for AI-powered review</div>
                        </div>
                    </a>
                    <a class="endpoint" href="/docs#/default/list_reviews_api_v1_reviews_get">
                        <span class="method get">GET</span>
                        <div>
                            <div class="path">/api/v1/reviews</div>
                            <div class="desc">List your code reviews</div>
                        </div>
                    </a>
                    <a class="endpoint" href="/docs#/default/get_review_api_v1_reviews__review_id__get">
                        <span class="method get">GET</span>
                        <div>
                            <div class="path">/api/v1/reviews/{review_id}</div>
                            <div class="desc">Get a review's full feedback</div>
                        </div>
                    </a>
                    <a class="endpoint" href="/docs#/default/suggest_api_versions_api_v1_suggest_post">
                        <span class="method post">POST</span>
                        <div>
                            <div class="path">/api/v1/suggest</div>
                            <div class="desc">Get API version suggestions</div>
                        </div>
                    </a>
                    <a class="endpoint" href="/api/v1/versions">
                        <span class="method get">GET</span>
                        <div>
                            <div class="path">/api/v1/versions</div>
                            <div class="desc">Browse known API versions</div>
                        </div>
                    </a>
                    <a class="endpoint" href="/docs#/default/register_api_v1_auth_register_post">
                        <span class="method post">POST</span>
                        <div>
                            <div class="path">/api/v1/auth/register</div>
                            <div class="desc">Create an account</div>
                        </div>
                    </a>
                    <a class="endpoint" href="/docs#/default/login_api_v1_auth_login_post">
                        <span class="method post">POST</span>
                        <div>
                            <div class="path">/api/v1/auth/login</div>
                            <div class="desc">Log in and get a token</div>
                        </div>
                    </a>
                </div>
            </div>

            <div class="footer">
                <p>AI Code Reviewer &middot; Open source under the <a href="https://github.com/KronozN/ai-code-reviewer">MIT License</a></p>
            </div>
        </body>
        </html>
        """
    
    @app.get("/health")
    async def health_check():
        """Health check endpoint"""
        return {"status": "healthy", "service": "AI Code Reviewer"}
    
    return app


app = create_app()


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        workers=settings.WORKERS
    )
