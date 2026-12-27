import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { cn } from "@/lib/cn";
import { hasLink, shown, type Entry, type IconValue, type ImageValue, type LinkValue, type StatusValue } from "@/lib/cms/document";

import { Artwork, AwaitingPill, ButtonLink, CardLink, Heading, MoreLink, onCards, SiteLink, type BodyProps } from "./parts";

type Step = Entry & { icon: IconValue; title: string; text: string; link: LinkValue; status: StatusValue; image: ImageValue };
type StepsContent = {
  eyebrow: string;
  heading: string;
  intro: string;
  stepLabel: string;
  steps: Step[];
  awaitingLabel: string;
  moreLink: LinkValue;
};
type Props = BodyProps<StepsContent>;
type ListProps = { steps: Step[]; content: StepsContent; dark: boolean };

/** "Steps": one set of content, four designs. */
export function StepsBody(props: Props) {
  const { content, layout, id, dark, joined } = props;
  if (layout === "path") return <Path {...props} />;
  const steps = shown(content.steps);
  const List = layout === "connected" ? Connected : layout === "journey" ? Journey : Numbered;
  return (
    <>
      <Heading id={id} text={content} dark={dark} joined={joined} align={layout === "journey" ? "center" : "left"} />
      {steps.length > 0 && <List steps={steps} content={content} dark={dark} />}
      <MoreLink link={content.moreLink} dark={dark} joined={joined} className={layout === "journey" ? "text-center" : undefined} />
    </>
  );
}

const Waiting = ({ step, content }: { step: Step; content: StepsContent }) =>
  step.status === "awaiting" ? <AwaitingPill className="mt-2">{content.awaitingLabel}</AwaitingPill> : null;

function Numbered({ steps, content, dark }: ListProps) {
  return (
    <div className={cn("relative mt-8", onCards(dark))}>
      <span
        aria-hidden="true"
        className="absolute top-12 right-[12%] left-[12%] hidden h-px border-t border-dashed border-gold/60 md:block"
      />
      <ol className="relative grid gap-4 md:grid-cols-3 lg:gap-5">
        {steps.map((step, index) => (
          <li key={step.id} className="relative">
            <Reveal index={index} className="h-full">
              <div className="group flex h-full flex-col rounded-card border border-line bg-white p-5 shadow-soft sm:p-6">
                <div className="flex items-center gap-3">
                  <span className="relative grid size-12 place-items-center rounded-full border-2 border-gold bg-white font-display text-xl font-semibold text-navy transition-colors duration-[var(--motion-base)] group-hover:bg-gold">
                    {content.stepLabel && <span className="sr-only">{content.stepLabel} </span>}
                    {index + 1}
                  </span>
                  {step.icon && <Icon name={step.icon} className="size-6 text-gold-dark" />}
                </div>
                <h3 className="mt-4 text-lg leading-snug font-semibold">{step.title}</h3>
                <Waiting step={step} content={content} />
                {step.text && <p className="mt-2 text-[0.95rem] leading-relaxed text-slate-text">{step.text}</p>}
                <Artwork image={step.image} className="mt-4 mb-0" />
                {hasLink(step.link) && (
                  <SiteLink
                    link={step.link}
                    className="mt-auto inline-flex items-center gap-1.5 pt-4 text-sm font-semibold text-blue-bright"
                  >
                    {step.link.label}
                    <Icon name="arrow-right" className="size-4 transition-transform group-hover:translate-x-1" />
                  </SiteLink>
                )}
              </div>
            </Reveal>
          </li>
        ))}
      </ol>
    </div>
  );
}

function Connected({ steps, content, dark }: ListProps) {
  return (
    <Reveal className="mt-8">
      <ol className={cn("grid overflow-hidden rounded-panel border border-line bg-white shadow-soft md:grid-cols-3", onCards(dark))}>
        {steps.map((step, index) => (
          <li
            key={step.id}
            className="group relative border-line p-5 transition-colors duration-[var(--motion-base)] hover:bg-mist/60 has-[a:focus-visible]:bg-mist/60 max-md:border-b max-md:last:border-b-0 sm:p-6 md:border-r md:last:border-r-0"
          >
            <div className="flex items-center gap-3">
              {step.icon && (
                <span className="grid size-11 place-items-center rounded-full bg-brand-gradient text-gold-light shadow-raised transition-transform duration-[var(--motion-smooth)] group-hover:scale-110">
                  <Icon name={step.icon} className="size-5" />
                </span>
              )}
              <span aria-hidden="true" className="font-display text-3xl font-semibold text-navy/15">
                {String(index + 1).padStart(2, "0")}
              </span>
            </div>
            <h3 className="mt-4 text-xl font-semibold">{step.title}</h3>
            <Waiting step={step} content={content} />
            {step.text && <p className="mt-1.5 text-sm leading-relaxed text-slate-text">{step.text}</p>}
            <Artwork image={step.image} className="mt-4 mb-0" />
            <CardLink link={step.link} className="mt-4" />
            {index < steps.length - 1 && (
              <span
                aria-hidden="true"
                className="absolute top-1/2 -right-3.5 z-20 hidden size-7 -translate-y-1/2 place-items-center rounded-full border border-line bg-white text-gold-dark shadow-soft md:grid"
              >
                <Icon name="arrow-right" className="size-3.5" />
              </span>
            )}
          </li>
        ))}
      </ol>
    </Reveal>
  );
}

function Journey({ steps, content, dark }: ListProps) {
  return (
    <ol className={cn("relative mx-auto mt-10 max-w-4xl", onCards(dark))}>
      <span
        aria-hidden="true"
        className="absolute top-2 bottom-2 left-[1.375rem] w-px bg-linear-to-b from-gold via-gold/50 to-gold md:left-1/2"
      />
      {steps.map((step, index) => {
        const right = index % 2 === 1;
        return (
          <li key={step.id} className="relative pb-8 pl-16 last:pb-0 md:grid md:grid-cols-2 md:gap-14 md:pl-0">
            <span className="absolute top-1 left-0 grid size-11 place-items-center rounded-full bg-navy font-display text-lg font-semibold text-gold-light shadow-raised ring-4 ring-mist md:left-1/2 md:-translate-x-1/2">
              {content.stepLabel && <span className="sr-only">{content.stepLabel} </span>}
              {index + 1}
            </span>
            <Reveal index={index} className={cn(right && "md:col-start-2")}>
              <div className="group hover-lift rounded-card">
                <div
                  className={cn(
                    "relative overflow-hidden rounded-card border border-line bg-white p-5 shadow-soft sm:p-6",
                    !right && "md:text-right",
                  )}
                >
                  <span
                    aria-hidden="true"
                    className={cn(
                      "pointer-events-none absolute top-2 font-display text-6xl leading-none font-bold text-navy/[0.06] select-none",
                      right ? "right-3" : "right-3 md:right-auto md:left-3",
                    )}
                  >
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <div className={cn("relative flex items-center gap-3", !right && "md:flex-row-reverse")}>
                    {step.icon && (
                      <span className="grid size-10 place-items-center rounded-xl bg-gold/15 text-gold-dark transition-transform duration-[var(--motion-smooth)] group-hover:scale-110">
                        <Icon name={step.icon} className="size-5" />
                      </span>
                    )}
                    <h3 className="text-2xl font-semibold">{step.title}</h3>
                  </div>
                  <Waiting step={step} content={content} />
                  {step.text && <p className="relative mt-3 leading-relaxed text-slate-text">{step.text}</p>}
                  <Artwork image={step.image} className="mt-4 mb-0" />
                  <CardLink link={step.link} className="mt-4" />
                </div>
              </div>
            </Reveal>
          </li>
        );
      })}
    </ol>
  );
}

function Path({ content, id }: Props) {
  const steps = shown(content.steps);
  return (
    <>
      <Heading id={id} text={content} dark introClass="mt-4 text-lg leading-relaxed">
        {hasLink(content.moreLink) && <ButtonLink link={content.moreLink} variant="outline-light" className="mt-6" />}
      </Heading>
      <Reveal index={1}>
        <div className="relative">
          <span aria-hidden="true" className="rule-gold absolute top-[2.6rem] right-[16%] left-[16%] hidden h-px sm:block" />
          <ol className="relative grid gap-4 sm:grid-cols-3">
            {steps.map((step, index) => (
              <li
                key={step.id}
                className="glass-dark relative flex items-center gap-4 rounded-card p-4 sm:flex-col sm:p-5 sm:text-center"
              >
                <span className="relative grid size-11 shrink-0 place-items-center rounded-full bg-gold font-display text-lg font-semibold text-navy shadow-glow-gold">
                  {content.stepLabel && <span className="sr-only">{content.stepLabel} </span>}
                  {index + 1}
                </span>
                <div>
                  <span className="inline-flex items-center gap-2 font-display text-xl font-semibold">
                    {step.icon && <Icon name={step.icon} className="size-5 text-gold-light" />}
                    {step.title}
                  </span>
                  {step.status === "awaiting" && content.awaitingLabel && (
                    <p className="mt-1 text-xs font-semibold text-gold-light">{content.awaitingLabel}</p>
                  )}
                  {step.text && <p className="mt-1 text-sm text-white/80">{step.text}</p>}
                  <Artwork image={step.image} className="mt-3 mb-0" />
                  <CardLink link={step.link} dark className="mt-2" />
                </div>
              </li>
            ))}
          </ol>
        </div>
      </Reveal>
    </>
  );
}
