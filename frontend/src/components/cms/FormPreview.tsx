import { FORM_PARTS, type FormField } from "@/components/forms/definitions";
import { Checkbox, FieldShell, FormGroup, RadioGroup, SelectInput, TextArea, TextInput } from "@/components/forms/fields";
import { Notice, SubmitButton } from "@/components/forms/FormStatus";
import { PublicForm } from "@/components/forms/PublicForm";
import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { visible } from "@/content/academics";
import type { FormWording } from "@/content/forms";
import { cn } from "@/lib/cn";
import { hasLink, shown } from "@/lib/cms/document";
import { formWordingFromCms, type FormContent } from "@/lib/cms/formWording";

import { Heading, muted, SiteLink, TextLink, type BodyProps } from "./parts";

/**
 * Any of the six forms with the wording of the section, through the same
 * mapping as the public website (lib/cms/formWording.ts). In the Admin Console
 * it is for looking at only: every field is switched off, nothing can be typed
 * or sent, and it never contacts the form service. On the public website
 * (Phase 2D) the section holds the working form instead, with that wording.
 */

/** Board, subject and course choices come from the academic records, never from this page. */
const RECORDS_ONLY = [{ value: "not_sure", label: "Not sure yet", order: 0, published: true }];
const RECORDS_NOTE = "The choices come from the academic records for the chosen class.";

const ignore = () => {};

function Field({ field, wording, id }: { field: FormField; wording: FormWording; id: string }) {
  const { name, kind, required } = field;
  const { copy, text: common } = wording;
  const text = copy.fields[name];
  const label = text?.label ?? name;
  const options = kind === "records" ? RECORDS_ONLY : visible(copy.options[name] ?? []);
  const help = kind === "records" ? [text?.help, RECORDS_NOTE].filter(Boolean).join(" ") : text?.help || undefined;
  const shared = { id, name, value: "", onChange: ignore, required, help };
  const className = field.wide ? "sm:col-span-2" : undefined;
  if (kind === "radio") {
    return (
      <div className={className}>
        <RadioGroup
          id={id}
          name={name}
          legend={label}
          value=""
          onChange={ignore}
          options={options}
          requiredMark={common.requiredMark}
        />
      </div>
    );
  }
  if (kind === "derived") {
    return (
      <div className="flex flex-col gap-1.5">
        <p className="text-sm font-semibold text-navy">{label}</p>
        <output className="flex min-h-[3.125rem] items-center rounded-xl border border-dashed border-navy/20 bg-mist/60 px-4 py-3 text-base font-medium text-navy">
          —
        </output>
        {text?.help && <p className="text-xs text-slate-text">{text.help}</p>}
      </div>
    );
  }
  return (
    <FieldShell
      id={id}
      label={label}
      required={required}
      requiredMark={common.requiredMark}
      optionalMark={common.optionalMark}
      help={help}
      className={className}
    >
      {kind === "select" || kind === "records" ? (
        <SelectInput {...shared} options={options} placeholder={text?.placeholder ?? ""} />
      ) : kind === "area" ? (
        <TextArea {...shared} rows={required ? 5 : 4} />
      ) : (
        <TextInput {...shared} placeholder={text?.placeholder || undefined} />
      )}
    </FieldShell>
  );
}

function ClosedForm({ content, id }: { content: FormContent; id: string }) {
  const { wording, missing } = formWordingFromCms(content);
  const { copy, text } = wording;
  // The contact form has the note for students in its first line, the enquiry form in a box.
  const inLine = content.form === "contact";
  const intro = [copy.intro, inLine && copy.minorNote].filter(Boolean).join(" ");
  const gap = inLine ? "gap-5" : "gap-6";
  return (
    <div className={cn("relative flex flex-col text-navy", gap)}>
      {missing.length > 0 && (
        <Notice tone="error" title="Wording missing: the public website will not show this form until it is added.">
          {missing.join("; ")}
        </Notice>
      )}
      {intro && <p className="text-sm text-slate-text">{intro}</p>}
      <Notice tone="warning" title={text.states.disabled.title}>
        {text.states.disabled.text || null}
      </Notice>
      {!inLine && copy.minorNote && <Notice tone="info">{copy.minorNote}</Notice>}
      <fieldset disabled className={cn("flex min-w-0 flex-col", gap)}>
        {visible(copy.groups).map((group, index) => (
          <FormGroup key={group.id} step={index + 1} legend={group.legend} description={group.description}>
            <div className="grid gap-5 sm:grid-cols-2">
              {(FORM_PARTS[content.form][group.id] ?? []).map((field) => (
                <Field key={field.name} field={field} wording={wording} id={`${id}-${field.name}`} />
              ))}
            </div>
          </FormGroup>
        ))}
        <Checkbox id={`${id}-privacy`} name="privacy_acknowledged" checked={false} onChange={ignore}>
          {text.privacy.label}{" "}
          {text.privacy.href && (
            <SiteLink
              link={{ href: text.privacy.href, newTab: content.privacyLink?.newTab }}
              className="font-semibold text-blue-bright underline underline-offset-2 hover:text-navy"
            >
              {text.privacy.linkLabel}
            </SiteLink>
          )}
          {text.privacy.href && "."}
        </Checkbox>
      </fieldset>
      <div className={cn("flex", inLine ? "justify-end" : "flex-col gap-3 sm:flex-row sm:items-center sm:justify-between")}>
        {!inLine && <p className="text-sm text-slate-text">{copy.noGuarantee}</p>}
        <SubmitButton phase="disabled" label={copy.submit} busyLabel={text.submitting} />
      </div>
    </div>
  );
}

/** The working form with the published wording; not shown at all if wording is missing. */
function LiveForm({ content }: { content: FormContent }) {
  const { wording, missing } = formWordingFromCms(content);
  if (missing.length > 0) {
    const state = wording.text.states.unavailable;
    return (
      <Notice tone="warning" title={state.title || undefined}>
        {state.text || null}
      </Notice>
    );
  }
  return <PublicForm form={content.form} wording={wording} />;
}

export function FormBody({ content, layout, id, dark, page }: BodyProps<FormContent>) {
  const points = shown(content.points);
  // On the public website (Phase 2D) the working form, which stays closed while
  // the forms are switched off; in the Admin Console a drawing that sends nothing.
  const form = (
    <div className={cn(dark && "rounded-panel bg-mist p-5 sm:p-6")}>
      {page.live ? <LiveForm content={content} /> : <ClosedForm content={content} id={id} />}
    </div>
  );
  const list = points.length > 0 && (
    <ul className="mt-4 space-y-4">
      {points.map((point) => (
        <li key={point.id} className="flex items-start gap-3">
          {point.icon && (
            <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-white/10 text-gold-light">
              <Icon name={point.icon} className="size-4.5" />
            </span>
          )}
          <div>
            <p className="font-semibold">{point.title}</p>
            {point.text && <p className="mt-0.5 text-sm leading-relaxed text-white/75">{point.text}</p>}
          </div>
        </li>
      ))}
    </ul>
  );
  if (layout === "panel-left") {
    const aside = content.asideHeading || content.asideText || hasLink(content.asideLink) || list;
    return (
      <>
        <div>
          <Heading id={id} text={content} dark={dark} />
          {aside && (
            <div className={cn("mt-6 rounded-card border border-gold/40 p-5", list ? "bg-brand-gradient text-white" : "bg-gold/[0.06]")}>
              {content.asideHeading && <h3 className="text-lg font-semibold">{content.asideHeading}</h3>}
              {content.asideText && <p className={cn("font-medium", !list && !dark && "text-navy")}>{content.asideText}</p>}
              {list}
              {hasLink(content.asideLink) && (
                <div className="mt-2">
                  <TextLink link={content.asideLink} dark={dark || Boolean(list)} />
                </div>
              )}
            </div>
          )}
        </div>
        <div className="min-w-0">{form}</div>
      </>
    );
  }
  return (
    <>
      <div className="min-w-0">
        <Heading id={id} text={content} dark={dark} />
        <div className="mt-6">{form}</div>
      </div>
      <aside aria-labelledby={content.asideHeading ? `${id}-aside` : undefined} className="lg:pt-2">
        <Reveal className="lg:sticky lg:top-24">
          <div className="rounded-panel bg-brand-gradient p-6 text-white shadow-floating" data-tone="dark">
            {content.asideHeading && (
              <h2 id={`${id}-aside`} className="text-xl font-semibold">
                {content.asideHeading}
              </h2>
            )}
            {content.asideText && <p className={cn("mt-2", muted(true))}>{content.asideText}</p>}
            {list}
            {hasLink(content.asideLink) && (
              <SiteLink
                link={content.asideLink}
                className="mt-5 inline-flex items-center gap-1.5 text-sm font-semibold text-gold-light underline-offset-2 hover:underline"
              >
                {content.asideLink.label}
                <Icon name="arrow-right" className="size-4" />
              </SiteLink>
            )}
          </div>
        </Reveal>
      </aside>
    </>
  );
}
