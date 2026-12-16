"""Optional XSD validation using locally acquired schemas, without network calls.

Install lxml in an isolated environment. Download the full XSD sets from the
sources in reference-architectures/order-to-cash/VALIDATION.md. Do not copy
third-party schemas into this repository without checking their licenses.
"""
import argparse
from pathlib import Path

PACK = Path(__file__).resolve().parents[1] / "reference-architectures/order-to-cash"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bpmn-xsd", required=True, type=Path)
    parser.add_argument("--archimate-xsd", required=True, type=Path)
    args = parser.parse_args()
    try:
        from lxml import etree
    except ImportError:
        parser.exit(2, "Optional dependency missing. Install lxml in an isolated environment.\n")

    class LocalResolver(etree.Resolver):
        def resolve(self, url, pubid, context):
            if url == "http://www.w3.org/2001/xml.xsd":
                return self.resolve_filename(str(args.archimate_xsd.resolve().parent / "xml.xsd"), context)

    xml_parser = etree.XMLParser(no_network=True, resolve_entities=False)
    xml_parser.resolvers.add(LocalResolver())
    for filename, xsd in (("order-to-cash.bpmn", args.bpmn_xsd),
                          ("order-to-cash.archimate.xml", args.archimate_xsd)):
        schema = etree.XMLSchema(etree.parse(str(xsd.resolve()), xml_parser))
        doc = etree.parse(str(PACK/filename), xml_parser)
        schema.assertValid(doc)
        print(filename + ": XSD validation passed")
    print("Schema validation is not a modelling-tool import or semantic conformance test.")


if __name__ == "__main__":
    main()
