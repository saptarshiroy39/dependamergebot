import Image from "next/image";
import Link from "next/link";
import { cookies } from "next/headers";

const APP_SLUG = process.env.NEXT_PUBLIC_APP_SLUG || "dependamergebot";
const btnCls =
  "inline-flex min-h-[44px] w-full items-center justify-center rounded-full bg-primary text-[0.85rem] font-semibold text-primary-foreground transition-colors hover:bg-[#8d57ec]";

export default async function HomePage() {
  const signedIn = (await cookies()).has("dm_session");

  return (
    <>
      <div className="mb-5 flex flex-col items-center gap-2.5 border-b border-dotted border-[#2f2c24] pb-3 text-center">
        <Image
          src="/dependamergebot.svg"
          alt="dependamergebot logo"
          width={72}
          height={72}
          priority
        />
        <h1 className="font-heading text-[2rem] leading-tight tracking-tight">
          {APP_SLUG}[bot]
        </h1>
      </div>
      <p className="mb-5 text-[0.85rem] leading-relaxed text-muted-foreground">
        Zero-YAML GitHub App that automatically merges open{" "}
        <code className="text-foreground">dependabot[bot]</code> PRs after your
        delay.
      </p>
      {signedIn ? (
        <div className="grid grid-cols-2 gap-2.5">
          <Link href="/settings" className={btnCls}>
            Go to Settings
          </Link>
          <form action="/api/logout" method="post">
            <button
              type="submit"
              className="inline-flex min-h-[44px] w-full cursor-pointer items-center justify-center rounded-full border border-border bg-muted/60 text-[0.85rem] font-medium text-muted-foreground transition-colors hover:border-primary hover:text-foreground"
            >
              Log out
            </button>
          </form>
        </div>
      ) : (
        <div className="space-y-2.5 text-center">
          <a
            href={`https://github.com/apps/${APP_SLUG}/installations/new`}
            className={btnCls}
          >
            Install on GitHub
          </a>
          <a
            href="/api/setup"
            className="inline-block text-[0.78rem] text-muted-foreground transition-colors hover:text-foreground"
          >
            Already installed? Sign in
          </a>
        </div>
      )}
    </>
  );
}
