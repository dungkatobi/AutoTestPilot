"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  Bot,
  CheckSquare,
  FileText,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Menu,
  Play,
  Settings,
  Webhook,
  X,
} from "lucide-react";
import {
  clearDemoSession,
  getDemoSession,
  getSupabaseClient,
  isSupabaseConfigured,
} from "@/lib/supabase";

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [userEmail, setUserEmail] = useState<string | null>(null);
  const [isDemo, setIsDemo] = useState(false);

  // Extract project ID if currently inside /projects/[id]/...
  const projectMatch = pathname?.match(/^\/projects\/([^/]+)/);
  const activeProjectId =
    projectMatch && projectMatch[1] !== "new" ? projectMatch[1] : null;

  useEffect(() => {
    if (pathname === "/login") return;

    const sb = getSupabaseClient();
    if (sb) {
      sb.auth.getSession().then(({ data }) => {
        if (data.session?.user?.email) {
          setUserEmail(data.session.user.email);
          setIsDemo(false);
        } else {
          const demo = getDemoSession();
          if (demo) {
            setUserEmail(demo.email);
            setIsDemo(true);
          } else {
            router.replace("/login");
          }
        }
      });
    } else {
      const demo = getDemoSession();
      setUserEmail(demo?.email || "demo@testpilot.ai");
      setIsDemo(true);
    }
  }, [pathname, router]);

  if (pathname === "/login") {
    return <>{children}</>;
  }

  const handleSignOut = async () => {
    const sb = getSupabaseClient();
    if (sb) {
      await sb.auth.signOut();
    }
    clearDemoSession();
    router.push("/login");
  };

  const mainNav = [
    { href: "/", label: "Dashboard", icon: LayoutDashboard },
    { href: "/projects", label: "Projects", icon: FolderKanban },
    { href: "/settings/ai", label: "AI Providers", icon: Settings },
  ];

  const projectNav = activeProjectId
    ? [
        {
          href: `/projects/${activeProjectId}/requirements`,
          label: "Requirements",
          icon: FileText,
        },
        {
          href: `/projects/${activeProjectId}/test-cases`,
          label: "Test Cases",
          icon: CheckSquare,
        },
        {
          href: `/projects/${activeProjectId}/api-testing`,
          label: "API Testing",
          icon: Webhook,
        },
        {
          href: `/projects/${activeProjectId}/automation`,
          label: "Automation",
          icon: Play,
        },
      ]
    : [];

  const isActive = (href: string) => {
    if (href === "/") return pathname === "/";
    return pathname?.startsWith(href);
  };

  const SidebarContent = () => (
    <div className="flex flex-col h-full bg-zinc-950 border-r border-zinc-800/80 w-64">
      <div className="flex items-center justify-between px-5 h-16 border-b border-zinc-800/80">
        <Link href="/" className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center text-indigo-400">
            <Bot className="w-5 h-5" />
          </div>
          <div>
            <span className="font-semibold text-zinc-100 tracking-tight">
              TestPilot
            </span>
            <span className="ml-1 text-xs font-medium text-indigo-400">AI</span>
          </div>
        </Link>
        <button
          onClick={() => setMobileOpen(false)}
          className="lg:hidden text-zinc-400 hover:text-zinc-200"
          aria-label="Close navigation"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto px-3 py-4 space-y-6">
        <div>
          <p className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
            Platform
          </p>
          <nav className="space-y-1">
            {mainNav.map((item) => {
              const Icon = item.icon;
              const active = isActive(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileOpen(false)}
                  className={`flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                    active
                      ? "bg-indigo-600/15 text-indigo-300 border border-indigo-500/25"
                      : "text-zinc-400 hover:text-zinc-100 hover:bg-zinc-900"
                  }`}
                >
                  <Icon className="w-4 h-4 shrink-0" />
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>

        {projectNav.length > 0 && (
          <div>
            <p className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
              Project Workspace
            </p>
            <nav className="space-y-1">
              {projectNav.map((item) => {
                const Icon = item.icon;
                const active = isActive(item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setMobileOpen(false)}
                    className={`flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                      active
                        ? "bg-indigo-600/15 text-indigo-300 border border-indigo-500/25"
                        : "text-zinc-400 hover:text-zinc-100 hover:bg-zinc-900"
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    {item.label}
                  </Link>
                );
              })}
            </nav>
          </div>
        )}
      </div>

      <div className="p-3 border-t border-zinc-800/80 space-y-2">
        {(!isSupabaseConfigured || isDemo) && (
          <div className="px-3 py-1.5 rounded-md bg-amber-500/10 border border-amber-500/20 text-[11px] text-amber-300 flex items-center gap-1.5">
            <Activity className="w-3.5 h-3.5 shrink-0" />
            <span>Dev / Demo Mode</span>
          </div>
        )}
        <div className="flex items-center justify-between px-3 py-2 rounded-lg bg-zinc-900/70 border border-zinc-800/80">
          <div className="min-w-0">
            <p className="text-xs font-medium text-zinc-200 truncate">
              {userEmail || "QA Engineer"}
            </p>
            <p className="text-[11px] text-zinc-500">
              {isSupabaseConfigured && !isDemo ? "Supabase Auth" : "Local Session"}
            </p>
          </div>
          <button
            onClick={handleSignOut}
            title="Sign out"
            className="p-1.5 rounded-md text-zinc-400 hover:text-rose-400 hover:bg-zinc-800 transition-colors"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-zinc-950 text-zinc-100">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block shrink-0">
        <div className="sticky top-0 h-screen">
          <SidebarContent />
        </div>
      </aside>

      {/* Mobile Sidebar Overlay */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-black/70 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative z-10 h-full">
            <SidebarContent />
          </div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="lg:hidden flex items-center justify-between px-4 h-14 border-b border-zinc-800 bg-zinc-950/90 backdrop-blur-sm sticky top-0 z-30">
          <button
            onClick={() => setMobileOpen(true)}
            className="p-2 -ml-2 text-zinc-400 hover:text-zinc-100"
            aria-label="Open navigation"
          >
            <Menu className="w-5 h-5" />
          </button>
          <span className="font-semibold text-sm text-zinc-100">
            TestPilot AI
          </span>
          <div className="w-6" />
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
