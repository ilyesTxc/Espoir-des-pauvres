import { ButtonLink } from "../components/ui/Button";
import { PageHeader } from "../components/ui/layout";

function ErrorPage({ title, text }: { title: string; text: string }) {
  return (
    <div className="flex flex-col items-start gap-4">
      <PageHeader title={title} />
      <p>{text}</p>
      <ButtonLink to="/app/dashboard">Back to the dashboard</ButtonLink>
    </div>
  );
}

export const NotFound = () => <ErrorPage title="Page not found" text="This page or this element does not exist." />;

export const Forbidden = () => <ErrorPage title="Access refused" text="Only an administrator can open this page." />;
