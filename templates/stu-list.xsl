<?xml version="1.0" encoding="utf-8"?>
<!-- *********************************************************************** -->
<!-- XSL template for TMOrganizer -->
<!-- Usage: Student manager printouts -->
<!-- Author: Hanöfner Harald -->
<!-- *********************************************************************** -->

<xsl:stylesheet version="1.0"
    xmlns:tmo="http://4hy.de/tmorganizer/printing"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:fo="http://www.w3.org/1999/XSL/Format"
    xmlns:str="http://exslt.org/strings"
    xmlns:dates="http://exslt.org/dates-and-times"
    xmlns:xalan="http://xml.apache.org/xalan"
    xmlns:javastr="xalan:java/java.lang.String">

  <xsl:import href="stu-styles.xsl"/>
  <xsl:output method="xml" indent="yes"/>

  <!-- get language from given parameter and load messages file -->
  <!-- Using example: "$messages/Name/tmsg[@lang=$lang]" -->
  <xsl:param name="lang" />
  <xsl:variable name="messages" select="document('messages.xml')/messages"/>

  <xsl:template match="/">
    <fo:root>
      <!-- some variables -->
      <xsl:variable name="allstudents" select="/tmo:tmodata/tmo:students/tmo:student"/>
      <xsl:variable name="selstudents" select="/tmo:tmodata/tmo:students/tmo:student[@selected='1']"/>

      <!-- defines the layout master -->
      <fo:layout-master-set>
        <fo:simple-page-master master-name="MasterPage"
              page-height="29.7cm" page-width="21.0cm" margin="0.8cm">
          <fo:region-body margin-top="1.5cm" margin-bottom="1.2cm"/>
          <fo:region-before extent="1.5cm"/>
          <fo:region-after extent="1.2cm" display-align="after"/>
        </fo:simple-page-master>
      </fo:layout-master-set>

      <!-- starts actual layout -->
      <fo:page-sequence master-reference="MasterPage">

        <!-- page header -->
        <fo:static-content flow-name="xsl-region-before">
          <fo:block border-bottom="2.0pt solid #575A5D" padding-bottom="1pt">
            <fo:table xsl:use-attribute-sets="table" border-bottom="0.7pt solid #575A5D">
              <fo:table-column column-width="50%"/>
              <fo:table-column column-width="50%"/>
              <fo:table-body>
                <fo:table-row>

                  <fo:table-cell xsl:use-attribute-sets="td" padding-bottom="0pt" display-align="after">
                    <fo:block xsl:use-attribute-sets="h2">
                      <fo:inline><xsl:value-of select="/tmo:tmodata/tmo:project/tmo:p_congregation"/></fo:inline>
                      <fo:inline>&#160;&#160;|&#160;&#160;</fo:inline>
                      <fo:inline><xsl:value-of select="count($selstudents)"/></fo:inline>
                      <fo:inline>&#160;<xsl:value-of select="$messages/Of/tmsg[@lang=$lang]"/>&#160;</fo:inline>
                      <fo:inline><xsl:value-of select="count($allstudents)"/></fo:inline>
                    </fo:block>
                  </fo:table-cell>

                  <fo:table-cell xsl:use-attribute-sets="td" padding-bottom="0pt" display-align="after">
                    <fo:block xsl:use-attribute-sets="h1" text-align="right">
                      <fo:inline><xsl:value-of select="$messages/Students/tmsg[@lang=$lang]"/></fo:inline>
                    </fo:block>
                  </fo:table-cell>

                </fo:table-row>
              </fo:table-body>
            </fo:table>
          </fo:block>
        </fo:static-content>

        <!-- page footer -->
        <fo:static-content flow-name="xsl-region-after">
          <fo:block xsl:use-attribute-sets="body" color="#575A5D" font-weight="bold" border-top="2.0pt solid #575A5D" padding-top="1pt">
            <fo:table xsl:use-attribute-sets="table" border-top="0.7pt solid #575A5D">
              <fo:table-column column-width="66%"/>
              <fo:table-column column-width="34%"/>
              <fo:table-body>
                <fo:table-row>

                  <fo:table-cell xsl:use-attribute-sets="td">
                    <fo:block>
                      <fo:inline><xsl:value-of select="str:split(/tmo:tmodata/tmo:project/tmo:p_cdt_iso, 'T')[1]"/></fo:inline>
                      <xsl:if test="/tmo:tmodata/tmo:project/tmo:p_cuser!=''">
                        <fo:inline>,&#160;<xsl:value-of select="/tmo:tmodata/tmo:project/tmo:p_cuser"/>
                        </fo:inline>
                      </xsl:if>
                    </fo:block>
                  </fo:table-cell>

                  <fo:table-cell xsl:use-attribute-sets="td" border-left="2.0pt solid #575A5D">
                    <fo:block text-align="center">
                      <fo:inline>TMOrganizer</fo:inline>
                    </fo:block>
                  </fo:table-cell>

                </fo:table-row>
              </fo:table-body>
            </fo:table>
          </fo:block>
        </fo:static-content>

        <!-- page body -->
        <fo:flow flow-name="xsl-region-body">
          <fo:block-container xsl:use-attribute-sets="body" font-size="8pt" border="0.7pt solid black">
            <fo:block>

              <!-- build student list -->
              <fo:table xsl:use-attribute-sets="table">
                <fo:table-column column-width="14%"/>
                <fo:table-column column-width="14%"/>
                <fo:table-column column-width="22%"/>
                <fo:table-column column-width="30%"/>
                <fo:table-column column-width="20%"/>

                <!-- header line: name, phone_no, email, group, annotations -->
                <fo:table-header font-size="10pt">
                  <fo:table-row>

                    <fo:table-cell xsl:use-attribute-sets="td3">
                      <fo:block font-weight="bold" text-align="left">
                          <fo:inline><xsl:value-of select="$messages/Name/tmsg[@lang=$lang]"/></fo:inline>
                      </fo:block>
                    </fo:table-cell>

                    <fo:table-cell xsl:use-attribute-sets="td3">
                      <fo:block font-weight="bold" text-align="center">
                          <fo:inline><xsl:value-of select="$messages/PhoneNo/tmsg[@lang=$lang]"/></fo:inline>
                      </fo:block>
                    </fo:table-cell>

                    <fo:table-cell xsl:use-attribute-sets="td3">
                      <fo:block font-weight="bold" text-align="center">
                          <fo:inline><xsl:value-of select="$messages/Email/tmsg[@lang=$lang]"/></fo:inline>
                      </fo:block>
                    </fo:table-cell>

                    <fo:table-cell xsl:use-attribute-sets="td3">
                      <fo:block font-weight="bold" text-align="center">
                          <fo:inline><xsl:value-of select="$messages/Group/tmsg[@lang=$lang]"/></fo:inline>
                      </fo:block>
                    </fo:table-cell>

                    <fo:table-cell xsl:use-attribute-sets="td3">
                      <fo:block font-weight="bold" text-align="center">
                          <fo:inline><xsl:value-of select="$messages/Annotations/tmsg[@lang=$lang]"/></fo:inline>
                      </fo:block>
                    </fo:table-cell>

                  </fo:table-row>
                </fo:table-header>

                <!-- body line: name, phone_no, email, group, annotations -->
                <fo:table-body>

                  <!-- iterate through all students -->
                  <xsl:for-each select="$selstudents">
                    <fo:table-row page-break-inside="avoid">
                      <xsl:if test="number(tmo:s_mode) &gt; 1">
                        <xsl:attribute name="color">#696969</xsl:attribute>
                      </xsl:if>

                      <fo:table-cell xsl:use-attribute-sets="td2">
                        <fo:block-container overflow="hidden">
                          <fo:block text-align="left">
                            <fo:inline>
                              <xsl:value-of select="tmo:s_name"/>
                            </fo:inline>
                          </fo:block>
                        </fo:block-container>
                      </fo:table-cell>

                      <fo:table-cell xsl:use-attribute-sets="td2">
                        <fo:block-container overflow="hidden">
                          <fo:block text-align="center">
                            <fo:inline>
                              <xsl:value-of select="tmo:s_phone_no"/>
                            </fo:inline>
                          </fo:block>
                        </fo:block-container>
                      </fo:table-cell>

                      <fo:table-cell xsl:use-attribute-sets="td2">
                        <fo:block-container overflow="hidden">
                          <fo:block text-align="center">
                            <fo:inline>
                              <xsl:value-of select="tmo:s_mailto"/>
                            </fo:inline>
                          </fo:block>
                        </fo:block-container>
                      </fo:table-cell>

                      <fo:table-cell xsl:use-attribute-sets="td2">
                        <fo:block-container overflow="hidden">
                          <fo:block text-align="center">
                            <fo:inline>
                              <xsl:value-of select="tmo:s_groups_str"/>
                            </fo:inline>
                          </fo:block>
                        </fo:block-container>
                      </fo:table-cell>

                      <fo:table-cell xsl:use-attribute-sets="td2">
                        <fo:block-container overflow="hidden">
                          <fo:block text-align="center" linefeed-treatment="preserve">
                            <xsl:value-of select="tmo:s_amsg"/>
                          </fo:block>
                          <fo:block text-align="center" linefeed-treatment="preserve">
                            <xsl:value-of select="tmo:s_comment"/>
                          </fo:block>
                        </fo:block-container>
                      </fo:table-cell>

                    </fo:table-row>
                  </xsl:for-each>
                </fo:table-body>
              </fo:table>

            </fo:block>
            <fo:block id="SV_RefID_PageTotal"/>
          </fo:block-container>

        </fo:flow>
      </fo:page-sequence>
    </fo:root>
  </xsl:template>
</xsl:stylesheet>
