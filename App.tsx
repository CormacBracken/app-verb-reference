import { useEffect, useState } from 'react';
import { createApplication, type Application } from './src/application/index.ts';
import { fixtureData } from './src/linguistic/index.ts';
import { localizedText } from './src/text/index.ts';
import { sessionDevice } from './src/device/session.ts';
import { ReferenceScreen } from './src/ui/ReferenceScreen.tsx';
export default function App() {
  const [application, setApplication] = useState<Application>();
  useEffect(() => {
    let active = true;
    void createApplication(fixtureData, sessionDevice, localizedText).then(app => { if (active) setApplication(app); });
    return () => { active = false; };
  }, []);
  return <ReferenceScreen application={application} build={fixtureData.build} text={localizedText} />;
}
