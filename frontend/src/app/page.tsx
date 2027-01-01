const APP_SLUG = process.env.NEXT_PUBLIC_APP_SLUG || "dependamergebot";

export default function HomePage() {
  return (
    <>
      <h1 className="mb-2.5 border-b border-dotted border-[#2f2c24] pb-2 font-heading text-[2rem] leading-tight tracking-tight">
        {APP_SLUG}
      </h1>
      <p className="mb-5 text-[0.85rem] leading-relaxed text-muted-foreground">
        Zero-YAML GitHub App that automatically merges open{" "}
        <code className="text-foreground">dependabot[bot]</code> PRs after your
        delay.
      </p>
      <a
        href={`https://github.com/apps/${APP_SLUG}/installations/new`}
        className="inline-flex min-h-[44px] w-full items-center justify-center rounded-full bg-primary text-[0.85rem] font-semibold text-primary-foreground transition-colors hover:bg-[#8d57ec]"
      >
        Install on GitHub
      </a>
    </>
  );
}
