// Browser-only test fixture for the real SQL registration and refresh components.
import {createRoot} from 'react-dom/client';
import {useState} from 'react';
import {SqlDatasetForm} from '../../src/features/connections/SqlDatasetForm';
import {ManagedSourcePanel} from '../../src/ManagedSourcePanel';
import {configureLanguage} from '../../src/i18n';
import type {Dataset} from '../../src/types';
import '../../src/style.css';
await configureLanguage('en');
function Fixture(){const [created,setCreated]=useState<Dataset|null>(null);return <main style={{maxWidth:760,margin:'24px auto',padding:16}}><h1>SQL incremental component fixture</h1><SqlDatasetForm connection="pilot" kind="sqlite" tables={['main.facts']} name="Append-only facts" timeout={60} onPreview={()=>{}} onCreated={async value=>{setCreated(value);}}/>{created?.managed_source&&<ManagedSourcePanel source={created.managed_source} onUpdated={async()=>{}}/>}</main>;}
createRoot(document.getElementById('root')!).render(<Fixture/>);
