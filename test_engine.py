import unittest, io, csv
from unittest.mock import patch
import engine as e

class FinderTest(unittest.TestCase):
    def record(self, **kwargs):
        r={'company':'Sample Pool Builders','city':'Miami','state':'FL','website':'https://sample.example','niche':'Swimming pools','source_url':'https://example.org/list','permission_status':'APPROVED'};r.update(kwargs);return r
    def test_import(self):
        a=e.import_file(b'Business Name,City,State,Category,Website\nSample,Miami,Florida,Pool Builders,sample.example\n','sample.csv','approved test licence','https://example.org')
        self.assertEqual(a[0]['state'],'FL');self.assertEqual(a[0]['permission_status'],'APPROVED');self.assertEqual(a[0]['website'],'https://sample.example')
    def test_missing_permission(self):
        with self.assertRaises(ValueError):e.import_file(b'Name\nTest','a.csv','')
    def test_unknown_source(self):
        self.assertEqual(e.import_file(b'Name\nTest','a.csv','test')[0]['permission_status'],'UNKNOWN')
    def test_dedup(self):
        self.assertEqual(len(e.dedup([self.record(),self.record(company='sample pool builders')])),1)
    def test_optout(self):
        r=e.dedup([self.record(),self.record(do_not_contact='yes')]);self.assertEqual(e.filter_rows(r,'FL','Miami',['Swimming pools'])[0],[])
    def test_different_city(self):
        self.assertEqual(len(e.dedup([self.record(),self.record(city='Orlando')])),2)
    def test_match_and_hold(self):
        r=[self.record(),self.record(company='Unknown',niche=''),self.record(company='Other',state='TX')];a,b=e.filter_rows(r,'FL','Miami',['Swimming pools']);self.assertEqual((len(a),len(b)),(1,1))
    def test_osm_query(self):
        q=e.osm_query('FL','Miami',['Landscape design']); self.assertIn('US-FL',q);self.assertIn('"name"="Miami"',q);self.assertIn('map_to_area',q)
    def test_osm(self):
        r=e.parse_osm({'elements':[{'type':'node','id':1,'tags':{'name':'Sample Landscaping','craft':'gardener'}},{'type':'node','id':2,'tags':{'name':'City Swimming Pool','leisure':'swimming_pool'}}]},'FL','Miami');self.assertEqual(len(r),1);self.assertIn('ODbL',r[0]['source_license'])
    def test_osm_warning(self):
        with self.assertRaises(RuntimeError):e.parse_osm({'remark':'timeout'},'FL','Miami')
    def test_parse_html(self):
        r=e.parse_html('<title>Sample Landscaping</title><a href="mailto:info@example.com">Email</a><a href="/projects">Projects</a><a href="https://www.instagram.com/sample/">IG</a><img src="a.jpg">','https://example.com');self.assertEqual(r['emails'],['info@example.com']);self.assertEqual(r['portfolio'],['https://example.com/projects']);self.assertIn('Landscape design',r['service_signals']);self.assertEqual(r['image_elements'],1)
    def test_private_and_restricted(self):
        with self.assertRaises(ValueError):e.checked_target('https://www.houzz.com')
        with self.assertRaises(ValueError):e.checked_target('http://127.0.0.1')
    def test_robots_denial(self):
        with patch('engine.get_page',return_value=(200,{},'User-agent: *\nDisallow: /')):
            self.assertFalse(e.allowed_by_robots('https://example.com').can_fetch(e.AGENT,'https://example.com/gallery'))
    def test_v2_export(self):
        out,fields=e.export_v2([self.record()]);self.assertEqual(out[0]['ad_status'],'NOT_CHECKED');self.assertEqual(out[0]['identity_status'],'UNVERIFIED');self.assertEqual(out[0]['creative_score'],'');self.assertIn('permission_status',fields)
    def test_formula_safety(self):
        self.assertIn("'=1+1",e.csv_bytes([{'company':'=1+1'}]).decode('utf-8-sig'))
    def test_excel_import(self):
        import pandas as pd
        f=io.BytesIO();pd.DataFrame([{'Name':'Sample','City':'Miami','State':'FL'}]).to_excel(f,index=False,engine='openpyxl');r=e.import_file(f.getvalue(),'sample.xlsx','test','https://example.org');self.assertEqual(r[0]['company'],'Sample')
if __name__=='__main__': unittest.main()
