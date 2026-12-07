import streamlit as st
import pandas as pd
import engine as e

st.set_page_config(page_title='Trellis Lead Finder',page_icon='🌿',layout='wide')
st.title('Trellis Lead Finder')
st.caption('TRELLIS MEDIA  /  Market discovery • Website evidence • Qualification handoff')
st.info('Research candidates, not qualified buyers. Live Houzz / Google Maps scraping is not included. Use only licensed or otherwise authorised imports. OpenStreetMap coverage is incomplete.')
for k,v in {'rows':[],'scope':[],'holds':[],'last_discovery':None,'audits':{}}.items():
    if k not in st.session_state: st.session_state[k]=v
with st.sidebar:
    st.header('01 / Target market')
    order=['FL','TX','CA','AZ','NC']+sorted(set(e.STATES)-{'FL','TX','CA','AZ','NC'},key=lambda x:e.STATES[x])
    state=st.selectbox('State',order,format_func=lambda x:e.STATES[x])
    choice=st.selectbox('City',e.CITIES.get(state,[])+['Other city'],key='city_'+state)
    city=st.text_input('Enter exact city name',key='custom_'+state) if choice=='Other city' else choice
    selected=st.multiselect('Business types',list(e.PATTERNS),default=list(e.PATTERNS)[:5])
    st.caption('Preset markets are outreach recommendations, not measured sales rankings. City searches use administrative boundaries; select suburbs separately.')
    if st.button('Clear this session',use_container_width=True):
        st.session_state.rows=[];st.session_state.scope=[];st.session_state.holds=[];st.session_state.audits={};st.rerun()

import_tab,discover_tab,review_tab,export_tab=st.tabs(['02  Import lists','03  Discover','04  Inspect & enrich','05  Export'])
with import_tab:
    st.subheader('Import your authorised business lists')
    files=st.file_uploader('CSV or Excel (.xlsx)',type=['csv','xlsx'],accept_multiple_files=True)
    basis=st.text_area('Documented reuse permission / licence',placeholder='Explain which agreement or licence permits commercial prospect research.')
    src=st.text_input('Fallback source URL (only if applicable to every row)',placeholder='https://…')
    approved=st.checkbox('I have verified the reuse permission for these files and will respect existing opt-outs.')
    if st.button('Import and deduplicate',type='primary',disabled=not(files and approved and basis.strip())):
        for f in files:
            try:
                r=e.import_file(f.getvalue(),f.name,basis,src); st.session_state.rows=e.dedup(st.session_state.rows+r); st.session_state.scope=[];st.session_state.holds=[];st.session_state.scope_label='None — apply filters again'; st.success(f'{f.name}: {len(r)} candidate records imported.')
            except Exception as ex: st.error(f'{f.name}: {ex}')
    st.metric('Unique records in session',len(st.session_state.rows))
    st.caption('Missing location/category or provenance is held for review. Imported claims are not treated as independently verified.')
with discover_tab:
    st.subheader(f'Open business discovery — {city or "select a city"}, {e.STATES[state]}')
    st.markdown('Search OpenStreetMap for candidate contractors in the selected city. Results depend on available tags and are not exhaustive. [© OpenStreetMap contributors, ODbL](https://www.openstreetmap.org/copyright).')
    @st.cache_data(ttl=86400,show_spinner=False,max_entries=100)
    def cached_discover(s,c,n): return e.discover(s,c,n)
    if st.button('Find businesses',type='primary',disabled=not(city.strip() and selected)):
        import time
        if st.session_state.last_discovery and time.monotonic()-st.session_state.last_discovery<30: st.warning('Please leave at least 30 seconds between discovery requests.')
        else:
            st.session_state.last_discovery=time.monotonic()
            try:
                with st.spinner('Checking open business data…'): found=cached_discover(state,city,tuple(selected))
                st.session_state.rows=e.dedup(st.session_state.rows+found); st.session_state.scope=[];st.session_state.holds=[];st.session_state.scope_label='None — apply filters again'; st.success(f'{len(found)} candidate records returned. Zero results does not mean no businesses exist.')
            except Exception as ex: st.error(f'Discovery unavailable: {ex}. Import authorised lists or try later; no bypass or automatic retries.')
    st.caption('One bounded query per city, capped at 500 OSM objects; public server limits apply. No mass nationwide jobs.')
with review_tab:
    st.subheader('Evidence dashboard')
    if st.button('Apply selected market and categories',type='primary',disabled=not(city.strip() and selected)):
        st.session_state.scope,st.session_state.holds=e.filter_rows(st.session_state.rows,state,city,selected)
        st.session_state.scope_label=f'{city}, {e.STATES[state]} | '+', '.join(selected)
    st.caption('Applied scope: '+st.session_state.get('scope_label','None — apply filters first'))
    scope=st.session_state.scope
    if scope:
        with st.expander('Optional batch website evidence (up to 5 businesses)'):
            eligible=[i for i,r in enumerate(scope) if r.get('website')]
            batch=st.multiselect('Select businesses',eligible,format_func=lambda i:scope[i]['company']+' — '+scope[i]['website'],max_selections=5,key='audit_batch')
            batch_allowed=st.checkbox('I have checked access permissions for each selected website.')
            if st.button('Run selected website audits',disabled=not(batch and batch_allowed)):
                progress=st.progress(0); completed=0
                for i in batch:
                    br=scope[i]
                    try: br.update(e.audit_website(br['website'])); completed+=1
                    except Exception as ex: br.update(website_audit_status='UNAVAILABLE',website_errors=str(ex),website_checked_at=e.now())
                    progress.progress((batch.index(i)+1)/len(batch))
                st.success(f'{completed} of {len(batch)} sites returned evidence. See individual results below.')
    c1,c2,c3=st.columns(3); c1.metric('Matched candidates',len(scope));c2.metric('Need category / location review',len(st.session_state.holds));c3.metric('Website audits',sum(bool(r.get('website_audit_status')) for r in scope))
    if scope:
        cols=['company','city','state','niche','website','email','phone','website_audit_status','service_signals','portfolio_urls']
        df=pd.DataFrame(scope).reindex(columns=cols).fillna('');st.dataframe(df,use_container_width=True,hide_index=True,column_config={'website':st.column_config.LinkColumn('Website')})
        ix=st.selectbox('Inspect a business',range(len(scope)),format_func=lambda i:scope[i]['company']+' — '+scope[i].get('website',''))
        r=scope[ix]; st.markdown('**Research links**')
        a,b,c=st.columns(3);a.link_button('Meta Ad Library',e.meta_link(r['company']));b.link_button('Find official website',e.search_link(r['company'],r['city'],r['state']));
        if r.get('source_url','').startswith(('https://','http://')): c.link_button('Original source',r['source_url'])
        for k in ('facebook','instagram','facebook_found','instagram_found','youtube_found','linkedin_found'):
            if r.get(k,'').startswith(('https://','http://')): st.link_button(k.replace('_found','').title(),r[k])
        for k in ['portfolio_urls','contact_urls']:
            for u in r.get(k,'').split(' | '):
                if u.startswith(('https://','http://')): st.link_button(k.replace('_urls','').title(),u)
        allow=st.checkbox('I checked that the selected business website permits this limited access.',key='site_permission')
        if st.button('Extract website evidence',disabled=not(allow and r.get('website'))):
            try:
                with st.spinner('Checking robots.txt and up to three permitted pages…'): r.update(e.audit_website(r['website']))
                st.success('Website evidence collected. Business identity, craftsmanship, ad status and budget remain unverified.')
            except Exception as ex: r.update(website_audit_status='UNAVAILABLE',website_errors=str(ex),website_checked_at=e.now());st.warning(str(ex))
        if r.get('website_audit_status'): st.json({k:v for k,v in r.items() if k.startswith('website_') or k in ['service_signals','image_elements','portfolio_urls','contact_urls']})
        st.markdown('**Manual observations (saved with research export only)**')
        with st.form('manual_'+str(ix)+'_'+e.norm(r['company'])):
            ads=st.selectbox('Meta ad observation',['Not checked','Active ads observed','No active ads observed','Inaccessible']); adurl=st.text_input('Ad Library evidence URL',value=r.get('manual_ad_url','')); quality=st.text_area('Project quality and content gap evidence',value=r.get('manual_creative_notes','')); media=st.text_area('Raw media, recurring and commercial evidence',value=r.get('manual_commercial_notes',''))
            if st.form_submit_button('Save observations'):
                r.update(manual_ad_observation=ads,manual_ad_url=adurl,manual_creative_notes=quality,manual_commercial_notes=media,manual_reviewed_at=e.now());st.success('Saved as observations, not verified qualification.')
    else: st.caption('No candidates selected yet. Import or discover, then apply the market filters.')
with export_tab:
    st.subheader('Export results and continue in Antigravity')
    st.warning('Session data is temporary. Download your work before leaving or restarting the cloud app. Do not commit lead files to a public repository.')
    rows=st.session_state.scope; all_rows=st.session_state.rows
    st.download_button('Download filtered research CSV',e.csv_bytes(rows),'trellis_research.csv','text/csv',disabled=not rows,type='primary')
    st.download_button('Download all records (archive)',e.csv_bytes(all_rows),'trellis_all_records.csv','text/csv',disabled=not all_rows)
    st.download_button('Download review queue',e.csv_bytes(st.session_state.holds),'trellis_review_queue.csv','text/csv',disabled=not st.session_state.holds)
    v2,fields=e.export_v2(rows);st.download_button('Download V2-compatible lead intake CSV',e.csv_bytes(v2,fields),'leads_v2_intake.csv','text/csv',disabled=not rows)
    st.caption('The V2 export deliberately leaves scores, identity and marketing evidence unverified. Supply the full research CSV to your existing Lead Intelligence OS alongside intake. Keep attribution on OSM-derived records; ODbL share-alike may apply to redistributed databases.')
    st.code('Use Trellis Lead Intelligence OS V2. Read leads_v2_intake.csv and trellis_research.csv. Reconcile existing records and opt-outs. Verify each candidate and manually inspect Meta ads and portfolio. Apply all mandatory gates, score >=85 and the 5% ceiling. Never infer budget or media rights. Prepare email/chat only; do not send automatically.',language=None)
