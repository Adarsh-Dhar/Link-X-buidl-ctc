"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import {
  LayoutDashboard,
  ShoppingCart,
  LineChart,
  MessageSquare,
  Settings,
  Terminal,
  Zap,
  BarChart,
} from "lucide-react";

const routes = [
  {
    label: "Dashboard",
    icon: LayoutDashboard,
    href: "/dashboard",
    color: "text-sky-500",
  },
  {
    label: "Alpha Market",
    icon: ShoppingCart,
    href: "/market",
    color: "text-pink-700",
  },
  {
    label: "Chat Agent",
    icon: MessageSquare,
    href: "/chat",
    color: "text-orange-700",
  },
  {
    label: "Node Register",
    icon: Zap,
    href: "/node_register",
    color: "text-emerald-400",
  },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <div className="space-y-4 py-4 flex flex-col h-full bg-background text-white w-64 border-r border-zinc-800">
      <div className="px-3 py-2 flex-1">
        <Link href="/dashboard" className="flex items-center pl-3 mb-14">
          <Terminal className="h-8 w-8 mr-4 text-green-500" />
          <h1 className="text-2xl font-bold">Alpha Agent</h1>
        </Link>
        <div className="space-y-1">
          {routes.map((route) => (
            <Link
              key={route.href}
              href={route.href}
              className={cn(
                "text-sm group flex p-3 w-full justify-start font-medium cursor-pointer hover:text-white hover:bg-white/10 rounded-lg transition",
                pathname === route.href ? "text-white bg-white/10" : "text-zinc-400"
              )}
            >
              <div className="flex items-center flex-1">
                <route.icon className={cn("h-5 w-5 mr-3", route.color)} />
                {route.label}
              </div>
            </Link>
          ))}
        </div>
      </div>
      {/* Bottom Section */}
      <div className="px-3 py-2">
        <Link
          href="/settings"
          className={cn(
            "text-sm group flex p-3 w-full justify-start font-medium cursor-pointer hover:text-white hover:bg-white/10 rounded-lg transition",
            pathname === "/settings" ? "text-white bg-white/10" : "text-zinc-400"
          )}
        >
          <div className="flex items-center flex-1">
            <Settings className="h-5 w-5 mr-3 text-gray-400" />
            Settings
          </div>
        </Link>
      </div>
    </div>
  );
}
